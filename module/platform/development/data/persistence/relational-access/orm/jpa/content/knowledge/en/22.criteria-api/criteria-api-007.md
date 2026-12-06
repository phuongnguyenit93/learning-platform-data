# Selecting Entities, DTOs, Aggregates, and Tuple

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Group:** Criteria API

A JPA query does not necessarily have to return whole entities. In many situations, an application needs only **a mutable entity**, **a subset of attributes for display**, **an aggregate metric**, or **a row containing multiple values not tied to a fixed DTO**. **Criteria API** lets you construct all of these selections as Java objects instead of concatenating JPQL strings.

For example, against the same **Product** entity, four requirements call for four different return shapes:

~~~text
Business requirement                  Appropriate return type
────────────────────────────────────────────────────────────────
Rename a Product                      Product (entity)
Card list: id, name, price            ProductCard (DTO)
Count active products                 Long (scalar aggregate)
Flexible report: category, count      Tuple (aliased fields)
~~~

Key differences:

- **Entity selection** returns managed entities when loaded in an active persistence context, carrying identity, associations, lazy loading, and dirty checking per actual state.
- **DTO projection** returns plain Java objects constructed from selected values, without a JPA entity lifecycle.
- **Scalar selection** returns a single value such as **Long**, **BigDecimal**, **String**, or **Double**; well suited for count, sum, avg, min, and max.
- **Tuple selection** returns multiple columns readable by **index**, **alias**, or **TupleElement**, useful for reports and dynamic queries.
- **`Object[]`** can also carry multiple values, yet positional casting is more error-prone than DTOs or `Tuple`.

This lesson aims to solidify understanding of **CriteriaQuery<T>**, **Root<T>**, **Selection<T>**, **CriteriaBuilder.construct**, **multiselect**, **Tuple**, aggregate functions, **groupBy**, **having**, and how to choose the right return type for business needs, performance, and maintainability.

## 1. Overview of Criteria API and result types

### 1.1. Why use Criteria API?

A JPQL query written as a string:

~~~java
List<Product> products = em.createQuery(
    """
    select p
    from Product p
    where p.active = true and p.price >= :minimum
    order by p.name
    """,
    Product.class
)
.setParameter("minimum", new BigDecimal("100000.00"))
.getResultList();
~~~

Can be expressed using Criteria API:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Product> cq = cb.createQuery(Product.class);
Root<Product> p = cq.from(Product.class);

cq.select(p)
  .where(
      cb.isTrue(p.get("active")),
      cb.greaterThanOrEqualTo(
          p.get("price"),
          new BigDecimal("100000.00")
      )
  )
  .orderBy(cb.asc(p.get("name")));

List<Product> products = em.createQuery(cq).getResultList();
~~~

Criteria API shines when you need to:
- Add or omit optional conditions without string concatenation;
- Reuse predicate groups and expressions;
- Build dynamic joins, sorting, and projections;
- Produce typed results within the bounds of the Java compiler;
- Organize complex queries into reusable methods.

However, **Criteria is not automatically faster than JPQL**, nor does it replace understanding schemas, SQL, database indexes, transactions, and queries involving NULL values.

### 1.2. Core interfaces

| Component | Role |
|---|---|
| EntityManager | Creates/executes queries and manages the persistence context |
| CriteriaBuilder | Builds predicates, expressions, aggregates, and constructor selections |
| CriteriaQuery<T> | Defines the query structure and result type T |
| Root<Product> | Source entity Product in FROM |
| Path<X> | Path to an entity or association attribute |
| Expression<T> | Typed expression that can be computed, selected, or filtered |
| Selection<T> | Describes a value or object selected by SELECT |
| Predicate | Boolean condition for WHERE/HAVING |
| Order | ORDER BY ordering directive |
| Join<X,Y> | Models a join across an association |
| Tuple | A result row containing multiple selections |

Central theme:

~~~java
CriteriaQuery<Product> entityQuery;
CriteriaQuery<ProductCard> dtoQuery;
CriteriaQuery<Long> countQuery;
CriteriaQuery<Tuple> tupleQuery;
CriteriaQuery<Object[]> arrayQuery;
~~~

The generic type parameter **T of CriteriaQuery<T> describes the type of one result row**, not the table/entity in FROM. A query `FROM Product` can perfectly well return `Long`, `ProductCard`, or `Tuple`.

### 1.3. Single-row results vs multi-row lists

Example:

~~~java
TypedQuery<Product> query = em.createQuery(cq);
List<Product> products = query.getResultList();
~~~

**getResultList()** models multiple rows and may be empty.

When a query guarantees a single row, such as an ungrouped count:

~~~java
Long count = em.createQuery(countQuery).getSingleResult();
~~~

**getSingleResult()** returns one row or throws an exception if zero or multiple rows exist (depending on query semantics). **Never assume every aggregate query with GROUP BY returns a single row**: a grouped aggregate can return multiple rows or zero rows.

## 2. Data model used in examples

To compare projection styles, we use a simple catalog. Each **Product** has price, stock quantity, status, and an optional relationship to **Category**.

### 2.1. Category entity

~~~java
package com.example.catalog;

import jakarta.persistence.*;

@Entity
@Table(name = "categories")
public class Category {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "code", nullable = false, unique = true, length = 40)
    private String code;

    @Column(name = "name", nullable = false, length = 120)
    private String name;

    protected Category() {}

    public Category(String code, String name) {
        this.code = code;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
}
~~~

### 2.2. Product entity

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(name = "sku", nullable = false, unique = true, length = 48)
    private String sku;

    @Column(name = "name", nullable = false, length = 160)
    private String name;

    @Column(name = "unit_price", precision = 19, scale = 2)
    private BigDecimal price;

    @Column(name = "stock_quantity")
    private Integer stockQuantity;

    @Column(name = "active", nullable = false)
    private boolean active;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {}

    public Product(
            String sku,
            String name,
            BigDecimal price,
            Integer stockQuantity,
            boolean active,
            Category category) {
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.stockQuantity = stockQuantity;
        this.active = active;
        this.category = category;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public Integer getStockQuantity() { return stockQuantity; }
    public boolean isActive() { return active; }
    public Instant getDeletedAt() { return deletedAt; }
    public Category getCategory() { return category; }

    public void rename(String nextName) {
        if (nextName == null || nextName.isBlank()) {
            throw new IllegalArgumentException("Invalid product name");
        }
        this.name = nextName;
    }
}
~~~

Examples use **jakarta.persistence** (Jakarta Persistence), not the legacy `javax.persistence` namespace of older applications. With Spring Data JPA/Hibernate, pick dependencies compatible with your application version.

### 2.3. Illustrative relational schema

~~~sql
CREATE TABLE categories (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT,
    sku VARCHAR(48) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    unit_price NUMERIC(19, 2),
    stock_quantity INTEGER,
    active BOOLEAN NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    category_id BIGINT REFERENCES categories(id)
);
~~~

This SQL suggests table shapes rather than prescribing a mandatory migration across all DBs/dialects. Because **price**, **stockQuantity**, and **category** are nullable, we will use rows with missing values to illustrate aggregates and joins.

### 2.4. Sample dataset

| SKU | Name | Category | Price | Stock | Active |
|---|---|---|---:|---:|---|
| P01 | Laptop Basic | Electronics | 12.000.000 | 3 | true |
| P02 | Wireless Mouse | Electronics | 350.000 | 20 | true |
| P03 | Office Chair | Furniture | 950.000 | 5 | true |
| P04 | Wooden Desk | Furniture | 2.500.000 | 0 | false |
| P05 | Mystery Item | NULL | NULL | NULL | true |
| P06 | USB Cable | NULL | 100.000 | 10 | true |
| P07 | Monitor Old | Electronics | 3.500.000 | 2 | false |

Assume initially **deletedAt IS NULL** for all 7 products. Both Electronics and Furniture categories already exist in the DB. Illustrative sums and counts in subsequent sections rely on these 7 rows, applying additional filters only where stated in a query.

## 3. Selecting the whole entity: CriteriaQuery<Product>

When the caller needs to work with **Product entities** and possibly update business fields, select `Root<Product>`:

~~~java
public List<Product> findActiveProducts(EntityManager em) {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Product> cq = cb.createQuery(Product.class);
    Root<Product> p = cq.from(Product.class);

    cq.select(p)
      .where(
          cb.isTrue(p.get("active")),
          cb.isNull(p.get("deletedAt"))
      )
      .orderBy(cb.asc(p.get("name")));

    return em.createQuery(cq).getResultList();
}
~~~

Key point: **cq.select(p)** means selecting the `Product` entity. Returned items are normally **managed entities** when loaded inside an active persistence context; JPA tracks their identity and dirty checking unless detached, cleared, or closed.

### 3.1. Use entities when dirty checking is needed

~~~java
@Transactional
public void renameProduct(long id, String newName) {
    Product product = em.find(Product.class, id);
    if (product == null) {
        throw new IllegalArgumentException("Product does not exist");
    }
    product.rename(newName);
    // UPDATE will be synchronized by JPA per transaction/flush.
}
~~~

If the query returned a `ProductCard` DTO instead of an entity, **renaming the DTO would emit no UPDATE**. DTOs are not tracked by the persistence context like entities.

### 3.2. Selecting an entity does not literally mean SQL SELECT *

An entity selection loads whatever state the provider decides is needed by the mapping. SQL may select mapped columns, yet never equate **select(root)** directly to a physical `SELECT *` statement.

Lazy associations, bytecode enhancement, fetch plans, and inheritance strategies can influence loaded columns/joins. Still, by API intent, **entity selection asks for an entity object**, not merely a few display columns.

### 3.3. CriteriaQuery<Product> can hold dynamic predicates

~~~java
public List<Product> findProducts(
        EntityManager em,
        BigDecimal minPrice,
        Boolean activeFilter) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Product> cq = cb.createQuery(Product.class);
    Root<Product> p = cq.from(Product.class);

    List<Predicate> conditions = new ArrayList<>();
    conditions.add(cb.isNull(p.get("deletedAt")));

    if (minPrice != null) {
        conditions.add(cb.greaterThanOrEqualTo(
            p.get("price"), minPrice));
    }

    if (activeFilter != null) {
        conditions.add(cb.equal(
            p.get("active"), activeFilter));
    }

    cq.select(p)
      .where(cb.and(conditions.toArray(new Predicate[0])))
      .orderBy(cb.asc(p.get("id")));

    return em.createQuery(cq).getResultList();
}
~~~

A Criteria query with `Root<Product>` can select entities, yet `CriteriaQuery<Product>` does not add any automatic WHERE; filters must be added intentionally. **cb.and(...)** combines constructed predicates rather than injecting raw user conditions into an unchecked JPQL fragment.

### 3.4. Distinguish entity root from entity return type

**Root<Product>** describes FROM. **CriteriaQuery<Product>** describes the result type.

The selection:

~~~java
cq.select(p);
~~~

is valid when the selection type matches the query's result type. If you want to return `Product` prices, create **CriteriaQuery<BigDecimal>** rather than keeping **CriteriaQuery<Product>** and calling `select(p.get("price"))`.

### 3.5. Entity results have identity; DTO results do not have persistence identity

Inside a single persistence context, two queries returning the same `Product` ID resolve via the identity map: for managed entities sharing identity, the context maintains a single instance.

A new DTO instantiated via constructor projection **does not use `Product`'s identity map** to guarantee reference uniqueness. If a query returns the same ID across two joined rows, you may receive two distinct DTO instances (depending on projection and distinctness), even though both represent the same underlying `Product`.

## 4. Selecting a single scalar attribute: CriteriaQuery<T>

If you need only a list of SKUs without hydrating entities:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<String> cq = cb.createQuery(String.class);
Root<Product> p = cq.from(Product.class);

cq.select(p.get("sku"))
  .where(cb.isTrue(p.get("active")))
  .orderBy(cb.asc(p.get("sku")));

List<String> skus = em.createQuery(cq).getResultList();
~~~

Elements in the result are `String`, not `Product`. JPA does not manage `String` as an entity.

### 4.1. Fetching a list of IDs

~~~java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Product> p = cq.from(Product.class);

cq.select(p.get("id"))
  .where(cb.isNull(p.get("deletedAt")));

List<Long> ids = em.createQuery(cq).getResultList();
~~~

This is a common choice for **ID-based pagination**, batch processing, or selecting target keys before loading entities. Scalar queries reduce entity instantiation and persistence context overhead compared to loading full `Product`s.

### 4.2. Fetching BigDecimal prices

~~~java
CriteriaQuery<BigDecimal> cq =
    cb.createQuery(BigDecimal.class);

Root<Product> p = cq.from(Product.class);

cq.select(p.get("price"))
  .where(cb.isNotNull(p.get("price")));

List<BigDecimal> prices = em.createQuery(cq).getResultList();
~~~

Use `BigDecimal` for currency when the entity maps to `BigDecimal`; never assume JPA returns `Double`. If NULL values are not filtered out, the list may contain `null` elements matching NULL column values depending on SELECT semantics and data.

### 4.3. Selecting a nullable attribute

Suppose 1 of the 7 Products has a NULL price:

~~~java
CriteriaQuery<BigDecimal> cq = cb.createQuery(BigDecimal.class);
Root<Product> p = cq.from(Product.class);
cq.select(p.get("price"));

List<BigDecimal> values = em.createQuery(cq).getResultList();
~~~

You can receive a `null` element. This **differs** from aggregate `sum(price)`: an aggregate computes across a row set and skips NULLs, rather than returning individual rows.

### 4.4. Selecting distinct scalars

~~~java
CriteriaQuery<String> cq = cb.createQuery(String.class);
Root<Product> p = cq.from(Product.class);

cq.select(p.get("name"))
  .distinct(true);
~~~

**distinct(true)** eliminates duplicate values per result/SQL/provider semantics. It does not mean "pick one entity per SKU" if you are selecting `Name`; two products sharing the same name produce the same scalar value and collapse under distinct.

### 4.5. Scalars never become managed

A `Long` ID returned by Criteria is neither a proxy nor a `Product`; calling **em.contains(id)** is invalid because the argument is not an entity. To edit a `Product`, load it:

~~~java
Product product = em.find(Product.class, id);
product.rename("New Name");
~~~

Never select a scalar or DTO and expect dirty checking.

## 5. Selecting DTOs with constructor projection

For a product listing page, you often need only **ID, SKU, Name, and Price**. Define a DTO representing the return contract:

~~~java
package com.example.catalog.dto;

import java.math.BigDecimal;

public record ProductCard(
    Long id,
    String sku,
    String name,
    BigDecimal price
) {}
~~~

This record is a Java value carrier; it is **not an `@Entity`** and has no dirty checking. On older Java versions lacking `record`, substitute a public class with a matching constructor and getters.

### 5.1. CriteriaBuilder.construct

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ProductCard> cq =
    cb.createQuery(ProductCard.class);

Root<Product> p = cq.from(Product.class);

cq.select(cb.construct(
    ProductCard.class,
    p.get("id"),
    p.get("sku"),
    p.get("name"),
    p.get("price")
))
.where(
    cb.isTrue(p.get("active")),
    cb.isNull(p.get("deletedAt"))
)
.orderBy(cb.asc(p.get("name")));

List<ProductCard> cards = em.createQuery(cq).getResultList();
~~~

**cb.construct(ProductCard.class, ...)** means: for each selected row, the provider instantiates a `ProductCard` using the constructor matching the selection list.

Compare with JPQL:

~~~java
select new com.example.catalog.dto.ProductCard(
    p.id, p.sku, p.name, p.price
)
from Product p
where p.active = true and p.deletedAt is null
order by p.name
~~~

Criteria constructor projection avoids embedding class-name strings and field lists inside JPQL strings.

### 5.2. Constructors must match count, order, and types

`ProductCard` has canonical constructor:

~~~java
ProductCard(Long id, String sku, String name, BigDecimal price)
~~~

Thus:

~~~java
cb.construct(
    ProductCard.class,
    p.get("id"),      // Long
    p.get("sku"),     // String
    p.get("name"),    // String
    p.get("price")    // BigDecimal
)
~~~

must align with the constructor. A common mistake:

~~~java
cb.construct(
    ProductCard.class,
    p.get("id"),
    p.get("price"), // BigDecimal instead of String sku
    p.get("name"),
    p.get("sku")
)
~~~

fails to match the intended constructor and can error at query creation or execution depending on provider.

Do not count on implicit conversions like **BigDecimal -> Double**, **Long -> Integer**, or **Timestamp -> Instant** when constructors expect a different type. Align mapped Java types and Criteria result types.

### 5.3. A DTO is not a partial entity

A `ProductCard` holds only selected fields:

~~~java
ProductCard card = ...;

// No lazy Product.category, @Version, or dirty checking.
// Purely projected data.
~~~

Modifying a field on a DTO (if mutable) **never issues an UPDATE to `Product`**. To update state, the service should load a managed `Product` by ID and invoke its domain method.

DTO projections also avoid N+1 lazy-getter traps when containing only scalars. However, **if a DTO embeds an entity reference** from another selection, that entity retains its lifecycle and lazy loading; wrapping it in a DTO does not erase ORM behavior.

### 5.4. DTOs reduce selected columns

Generated SQL may resemble:

~~~sql
SELECT p.id, p.sku, p.name, p.unit_price
FROM products p
WHERE p.active = true AND p.deleted_at IS NULL
ORDER BY p.name;
~~~

The provider selects only expressions required for the DTO without assembling full `Product` entities. This fits **read-only views**, list pages, or API responses well, especially when entities carry wide columns or associations.

Even so, do not claim DTO projections are always faster than entities across every workload: join shape, indexes, caches, DB round trips, object allocations, and query complexity all matter.

### 5.5. Constructor DTOs are an API design decision

`ProductCard` acts as a read-model contract:
- Contains only fields needed by the screen;
- Avoids exposing sensitive internal entity fields;
- Versions independently from internal persistence mappings;
- Prevents accidental JSON serialization of lazy associations;
- Decouples HTTP APIs from the persistence model.

When renaming fields or refactoring constructors, update projection queries alongside them; DTO constructors do not adapt automatically when entity properties change.

## 6. Selecting multiple attributes with Object[]

When no dedicated DTO exists yet, JPA can return each row as an `Object` array.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Object[]> cq = cb.createQuery(Object[].class);
Root<Product> p = cq.from(Product.class);

cq.multiselect(
    p.get("id"),
    p.get("name"),
    p.get("price")
)
.where(cb.isTrue(p.get("active")))
.orderBy(cb.asc(p.get("id")));

List<Object[]> rows = em.createQuery(cq).getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];
    String name = (String) row[1];
    BigDecimal price = (BigDecimal) row[2];

    System.out.println(id + " / " + name + " / " + price);
}
~~~

**`Object[]` element ordering** depends strictly on selection order in `multiselect`:
- `row[0]`: ID;
- `row[1]`: name;
- `row[2]`: price.

No field names protect you if someone changes query selection order.

### 6.1. Risks of using Object[]

If you swap:

~~~java
cq.multiselect(
    p.get("name"),
    p.get("id"),
    p.get("price")
);
~~~

without updating the casting code:

~~~java
Long id = (Long) row[0];
~~~

throws `ClassCastException` because `row[0]` is now a `String`.

`Object[]` fits short repository-internal queries, yet magic positional indices should never leak into controllers, services, or reporting layers. Once data contracts stabilize, constructor DTOs are cleaner.

### 6.2. When a selection yields NULL

A row for a `Product` with a NULL price contains:

~~~java
row[2] == null
~~~

This works cleanly when read into a `BigDecimal` reference. Casting and immediately unboxing:

~~~java
double amount = ((BigDecimal) row[2]).doubleValue();
~~~

throws `NullPointerException` when price is NULL. When prices can be missing, DTOs and handler code must model nullability explicitly.

### 6.3. CriteriaBuilder.array

Another form is:

~~~java
CriteriaQuery<Object[]> cq = cb.createQuery(Object[].class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.array(
    p.get("id"),
    p.get("sku"),
    p.get("name")
));
~~~

**cb.array(...)** builds an `Object[]`-typed compound selection. For selecting multiple attributes, **cq.multiselect(...)** is usually easier to read. Avoid arbitrarily nesting compound selections; JPA restricts tuple-valued and array-valued nested selections inside `multiselect`.

### 6.4. Single column vs multiple columns

~~~java
CriteriaQuery<String> cq = cb.createQuery(String.class);
Root<Product> p = cq.from(Product.class);
cq.select(p.get("sku"));
~~~

returns `List<String>`. Switching to:

~~~java
CriteriaQuery<Object[]> cq = cb.createQuery(Object[].class);
Root<Product> p = cq.from(Product.class);
cq.multiselect(p.get("sku"), p.get("name"));
~~~

returns `List<Object[]>`. **The `CriteriaQuery` type dictates the shape of each result row.** Never write `Object[]` handling for a query returning a single scalar.

## 7. Tuple: multiple values with explicit aliases

**Tuple** provides a more structured alternative to `Object[]`. It holds multiple selections per row, accessible by:
- **Index**: `get(0)`, `get(1)`;
- **Alias**: `get("id")`, `get("price")`;
- **TupleElement**: `get(element)` when inspecting selection metadata.

### 7.1. Creating CriteriaQuery<Tuple>

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Product> p = cq.from(Product.class);

cq.multiselect(
    p.get("id").alias("id"),
    p.get("sku").alias("sku"),
    p.get("price").alias("price")
)
.where(cb.isTrue(p.get("active")))
.orderBy(cb.asc(p.get("id")));

List<Tuple> rows = em.createQuery(cq).getResultList();
~~~

Reading rows:

~~~java
for (Tuple row : rows) {
    Long id = row.get("id", Long.class);
    String sku = row.get("sku", String.class);
    BigDecimal price = row.get("price", BigDecimal.class);

    System.out.println(id + " " + sku + " " + price);
}
~~~

**Aliases** must be specified accurately and uniquely within selections to support name-based access. If an alias does not exist or the requested class does not match the value, the `Tuple` API can throw `IllegalArgumentException`.

### 7.2. Accessing by position

~~~java
Tuple first = rows.get(0);

Long id = first.get(0, Long.class);
String sku = first.get(1, String.class);
BigDecimal price = first.get(2, BigDecimal.class);
~~~

Positional lookup shares `Object[]`'s fragility under reordered selections. Alias lookup is far easier to maintain, especially in wide reports.

### 7.3. Accessing via TupleElement

~~~java
Tuple first = rows.get(0);

for (TupleElement<?> element : first.getElements()) {
    String alias = element.getAlias();
    Class<?> javaType = element.getJavaType();
    Object value = first.get(element);

    System.out.println(alias + " [" + javaType + "] = " + value);
}
~~~

**getElements()** returns metadata for each field in the `Tuple`. This supports dynamic column reporting, CSV exporters, and query inspection utilities.

Note that **Tuple metadata** describes query selections, not physical metadata of every column in the underlying table. Aliases can be null if left unnamed; in that case never rely on alias as a map key.

### 7.4. Selecting Tuple with cb.tuple(...)

Instead of `multiselect`:

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Product> p = cq.from(Product.class);

cq.select(cb.tuple(
    p.get("id").alias("id"),
    p.get("name").alias("name"),
    p.get("price").alias("price")
));
~~~

**cb.tuple(...)** builds a `Tuple` compound selection. Both this and **cq.multiselect(...)** are valid; follow one consistent style across a codebase.

### 7.5. Aliases are projection labels only

The `"price"` alias in:

~~~java
p.get("price").alias("price")
~~~

neither renames the entity attribute nor creates a DB column or alters schemas. It merely labels that selection in the query.

Example:

~~~java
cb.sum(p.<BigDecimal>get("price")).alias("totalPrice")
~~~

lets you read the aggregate value under the name **totalPrice** from the `Tuple`. Aliases need not match Java property names.

### 7.6. Duplicate alias errors

Avoid:

~~~java
cq.multiselect(
    p.get("sku").alias("value"),
    p.get("name").alias("value")
);
~~~

Within a compound selection, JPA requires distinct assigned aliases; duplicate aliases can throw `IllegalArgumentException` while building the query. Use clear, distinct aliases such as **sku** and **productName**.

### 7.7. Tuple works well for dynamic reports

Suppose users pick report columns dynamically:
- SKU and Name;
- SKU, Name, and Price;
- SKU, Price, and CategoryName.

Because every combination has different field counts, creating a separate DTO class for every permutation becomes cumbersome. `Tuple` paired with a controlled list of aliased `Selection`s allows clean name-based reads.

Never pass arbitrary user-supplied property names straight into **p.get(userInput)** without a whitelist: callers could probe sensitive fields, trigger errors on missing attributes, or invoke costly paths. Maintain an explicit registry of permitted columns.

### 7.8. Tuple is neither an entity nor dirty-checked

~~~java
Tuple row = ...;
BigDecimal price = row.get("price", BigDecimal.class);
~~~

This value is only part of a query result. Changing values read from a `Tuple` will never update `Product`. If you include the `Product` entity itself:

~~~java
cq.multiselect(
    p.alias("product"),
    p.get("price").alias("price")
);
~~~

then **row.get("product", Product.class)** is an entity selection and can be managed, whereas **row.get("price", BigDecimal.class)** remains a scalar. Wrapping inside a `Tuple` neither strips lifecycle from selected entities nor confers lifecycle onto remaining scalars.

## 8. DTO, Object[], and Tuple: which to choose?

| Criterion | DTO constructor | Object[] | Tuple |
|---|---|---|---|
| Result type | Application class/record | `Object` array | `jakarta.persistence.Tuple` |
| Field access | DTO property/accessor names | Index | Alias, index, `TupleElement` |
| Contract strength | Clear, stable | Weak | Clear when aliases stay consistent |
| Evolving query structure | Update DTO/constructor | Positional drift prone | Easy to adjust aliases/selections |
| API responses | Suitable | Discouraged directly | Map out to DTO/response |
| Dynamic-column reports | Less convenient | Possible, hard to read | Well suited |
| Managed entity? | No, if scalar fields only | No | No, unless an entity is selected as an element |
| Runtime risk | Constructor mismatch | `ClassCastException` on index | Alias or type mismatch |

Practical guidelines:

1. **Need entity mutation or domain lifecycle:** select the entity.
2. **Fixed read model for APIs/services:** choose a DTO.
3. **Need a single field:** select a scalar.
4. **Dynamic reports or ad-hoc queries lacking a DTO:** choose `Tuple`.
5. **Very brief internal queries:** `Object[]` is acceptable if kept strictly local.

### 8.1. Limits of type safety

`CriteriaQuery<T>` gives the compiler generic type information for the result. Yet when using string-based paths:

~~~java
p.get("price")
~~~

the compiler cannot verify that the entity truly owns a `price` property returning `BigDecimal`. Property typos and constructor mismatches can still surface at runtime.

You can use a generated static metamodel:

~~~java
p.get(Product_.price)
~~~

when the project configures a JPA metamodel generator and `Product_` exists, improving compile-time checking. **`Product_` is not automatically generated in every project**; remaining examples use string paths for clarity and minimal setup.

### 8.2. Projections do not replace authorization

If an entity has **costPrice**, **secretNote**, or sensitive customer data, projecting only public fields into a DTO helps API safety. Still, you must enforce:
- Who is authorized to view this `Product`?
- Are tenant/owner filters always applied?
- Should soft-deleted rows be excluded?
- Are any selected fields restricted?

Choosing a DTO does not authenticate callers or enforce security predicates.

## 9. Aggregate values: count, sum, average, min, and max

Aggregate functions let the database process a dataset and return summary numbers rather than loading every entity to compute totals in Java.

Common `CriteriaBuilder` functions:

| Method | Meaning | Typical result type |
|---|---|---|
| `cb.count(expression)` | Counts non-NULL values; `count(root)` counts rows | `Long` |
| `cb.countDistinct(expression)` | Counts distinct non-NULL values | `Long` |
| `cb.sum(expression)` | Sum of numeric values | Depends on expression type; mind number types |
| `cb.sumAsLong(integerExpression)` | Sums `Integer` values as `Long` | `Long` |
| `cb.sumAsDouble(floatExpression)` | Sums `Float` values as `Double` | `Double` |
| `cb.avg(expression)` | Arithmetic average of non-NULL numeric values | `Double` |
| `cb.min(expression)` | Minimum numeric value | Matching numeric type |
| `cb.max(expression)` | Maximum numeric value | Matching numeric type |
| `cb.greatest(expression)` | Maximum of a `Comparable` expression | Comparable type |
| `cb.least(expression)` | Minimum of a `Comparable` expression | Comparable type |

These methods return **`Expression<T>`** and do not run the query immediately. Execution happens upon calling **`em.createQuery(cq).getResultList()` / `getSingleResult()`**.

### 9.1. COUNT: total Product count

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.count(p));

Long productCount = em.createQuery(cq).getSingleResult();
~~~

Across our 7-product dataset, this returns **7** without additional filters.

**cb.count(p)** counts `Product` entity rows in the result set. The standard JPA return type for `COUNT` is **`Long`**, not `Integer`.

Adding `WHERE`:

~~~java
cq.select(cb.count(p))
  .where(cb.isTrue(p.get("active")));
~~~

returns **5** active products (P01, P02, P03, P05, P06).

### 9.2. COUNT(expression) differs from COUNT(root)

When `price` is nullable:

~~~java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.count(p.get("price")));

Long withPrice = em.createQuery(cq).getSingleResult();
~~~

The sample dataset has one product with a NULL price, so **count(price) = 6** while **count(p) = 7**.

Explanation:

~~~text
COUNT(Product rows)           = 7
COUNT(non-NULL price)         = 6
Products with NULL price      = 1
~~~

To count products with a NULL price, use `WHERE`:

~~~java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.count(p))
  .where(cb.isNull(p.get("price")));

Long withoutPrice = em.createQuery(cq).getSingleResult();
~~~

The result is **1**.

Never use **count(price)** expecting it to include NULL values. That distinction between counting roots and counting nullable attributes is fundamental.

### 9.3. COUNT DISTINCT

To count distinct price values:

~~~java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.countDistinct(p.get("price")));
~~~

In our dataset this equals 6 because all six non-NULL prices differ. If two products shared a price, **countDistinct(price)** would be lower than **count(price)**.

`COUNT DISTINCT` does not mean "distinct entity count" in every query; it counts distinct values of the **selected expression**. For instance:
- `countDistinct(price)` counts distinct price points;
- `countDistinct(category.id)` counts distinct category IDs appearing on associated products, ignoring NULLs under aggregate semantics;
- `countDistinct(product.id)` counts distinct Product IDs.

### 9.4. SUM: summing prices

For `BigDecimal` `price`:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<BigDecimal> cq =
    cb.createQuery(BigDecimal.class);

Root<Product> p = cq.from(Product.class);

cq.select(cb.sum(p.<BigDecimal>get("price")));

BigDecimal total = em.createQuery(cq).getSingleResult();
~~~

Across the dataset:

~~~text
12.000.000
+  350.000
+  950.000
+2.500.000
+  100.000
+3.500.000
------------
19.400.000 VND
~~~

P05 has a NULL price, so it **contributes nothing to the sum**. `SUM` does not implicitly treat NULL as zero; it ignores NULLs per aggregate semantics.

When filtering active products:

~~~java
cq.select(cb.sum(p.<BigDecimal>get("price")))
  .where(cb.isTrue(p.get("active")));
~~~

the result is **13.400.000** because P04 and P07 are inactive, and P05 is active yet has a NULL price.

### 9.5. SUM on Integer: use sumAsLong when needed

`stockQuantity` is mapped as `Integer`:

~~~java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.sumAsLong(p.<Integer>get("stockQuantity")));

Long stockTotal = em.createQuery(cq).getSingleResult();
~~~

Across the dataset: 3 + 20 + 5 + 0 + 10 + 2 = **40** (P05 NULL contributes nothing).

**sumAsLong** explicitly produces a `Long` total when summing many `Integer` values, preventing type confusion and 32-bit integer overflow.

### 9.6. AVG: returns Double

~~~java
CriteriaQuery<Double> cq = cb.createQuery(Double.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.avg(p.<BigDecimal>get("price")));

Double average = em.createQuery(cq).getSingleResult();
~~~

Per JPA rules, `AVG` returns **`Double`** for numeric expressions. Against our dataset, the denominator is **6** non-NULL prices, not 7 products:

~~~text
19.400.000 / 6 ≈ 3.233.333,33 VND
~~~

**Monetary note:** `Double` is binary floating point and cannot represent all decimal numbers exactly. When computing legal amounts, taxes, or exchange rates requiring strict rounding rules, compute with `BigDecimal` and explicit rounding; never treat `AVG`'s `Double` directly as a formatted currency figure. Instead, select `BigDecimal` `SUM` and non-null `COUNT` into a DTO, then divide in Java using `BigDecimal` with an explicit `MathContext` or `RoundingMode`.

### 9.7. MIN and MAX

~~~java
CriteriaQuery<BigDecimal> cqMin =
    cb.createQuery(BigDecimal.class);

Root<Product> pMin = cqMin.from(Product.class);
cqMin.select(cb.min(pMin.<BigDecimal>get("price")));

BigDecimal lowest = em.createQuery(cqMin).getSingleResult();
~~~

Similarly for `MAX`:

~~~java
CriteriaQuery<BigDecimal> cqMax =
    cb.createQuery(BigDecimal.class);

Root<Product> pMax = cqMax.from(Product.class);
cqMax.select(cb.max(pMax.<BigDecimal>get("price")));

BigDecimal highest = em.createQuery(cqMax).getSingleResult();
~~~

In our dataset:
- `MIN(price)` = **100.000** (P06);
- `MAX(price)` = **12.000.000** (P01).

Neither treats NULL as zero. If every price is NULL or zero rows match, the result is NULL.

### 9.8. MIN/MAX on non-numeric Comparable attributes

For suitable `Comparable` types such as timestamps, `CriteriaBuilder` provides **least** and **greatest**:

~~~java
CriteriaQuery<Instant> cq = cb.createQuery(Instant.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.greatest(p.<Instant>get("deletedAt")));

Instant latestDeletion = em.createQuery(cq).getSingleResult();
~~~

If every `deletedAt` is NULL, `latestDeletion` evaluates to NULL under aggregate semantics. Use **greatest/least** for general `Comparable` extrema, and **min/max** for numeric attributes.

### 9.9. Aggregates over empty sets

Scenario:

~~~java
Predicate impossible = cb.equal(p.get("sku"), "DOES-NOT-EXIST");
~~~

When `WHERE` matches zero rows, an aggregate query **without GROUP BY** typically still yields one result row:
- **COUNT** returns **0L**;
- **SUM** returns **null**;
- **AVG** returns **null**;
- **MIN/MAX** return **null**.

Distinguish clearly:
- "One row holding 0 or null from an ungrouped aggregate";
- "Zero groups, so a `GROUP BY` query returns an empty list".

This distinction governs whether to call **getSingleResult()** or **getResultList()**.

### 9.10. COALESCE when a zero total is wanted

If business logic wants `BigDecimal.ZERO` when no priced items exist:

~~~java
CriteriaQuery<BigDecimal> cq =
    cb.createQuery(BigDecimal.class);
Root<Product> p = cq.from(Product.class);

Expression<BigDecimal> sumPrice =
    cb.sum(p.<BigDecimal>get("price"));

cq.select(cb.coalesce(sumPrice, BigDecimal.ZERO));
~~~

`COALESCE` replaces a NULL **aggregate result** with 0 without inventing a fake product priced at 0. That differs from converting every NULL price into 0 before averaging: the two produce different averages.

## 10. Combining multiple aggregates in a Tuple

Dashboards often need several metrics at once:
- Product count;
- Priced product count;
- Total price;
- Minimum and maximum prices.

One query can select multiple aggregate expressions:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Product> p = cq.from(Product.class);

cq.multiselect(
    cb.count(p).alias("productCount"),
    cb.count(p.get("price")).alias("pricedCount"),
    cb.sum(p.<BigDecimal>get("price")).alias("totalPrice"),
    cb.min(p.<BigDecimal>get("price")).alias("minimumPrice"),
    cb.max(p.<BigDecimal>get("price")).alias("maximumPrice")
);

Tuple summary = em.createQuery(cq).getSingleResult();

Long productCount = summary.get("productCount", Long.class);
Long pricedCount = summary.get("pricedCount", Long.class);
BigDecimal totalPrice = summary.get("totalPrice", BigDecimal.class);
BigDecimal minPrice = summary.get("minimumPrice", BigDecimal.class);
BigDecimal maxPrice = summary.get("maximumPrice", BigDecimal.class);
~~~

Across the 7-product dataset:
- `productCount` = 7;
- `pricedCount` = 6;
- `totalPrice` = 19.400.000;
- `minimumPrice` = 100.000;
- `maximumPrice` = 12.000.000.

Combining aggregates saves round trips compared to running five separate queries, though SQL plan cost still depends on data volume, indexes, and DB engine.

### 10.1. DTO for a stable dashboard

When dashboard fields follow a fixed contract, define:

~~~java
public record ProductMetrics(
    Long productCount,
    Long pricedCount,
    BigDecimal totalPrice,
    BigDecimal minimumPrice,
    BigDecimal maximumPrice
) {}
~~~

And:

~~~java
CriteriaQuery<ProductMetrics> cq =
    cb.createQuery(ProductMetrics.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.construct(
    ProductMetrics.class,
    cb.count(p),
    cb.count(p.get("price")),
    cb.sum(p.<BigDecimal>get("price")),
    cb.min(p.<BigDecimal>get("price")),
    cb.max(p.<BigDecimal>get("price"))
));

ProductMetrics metrics = em.createQuery(cq).getSingleResult();
~~~

A query can construct an **aggregate DTO** directly. There is no rule that "aggregates must return `Tuple`"; `Tuple` is simply one option for returning multiple values.

### 10.2. DTO vs Tuple for metrics?

**DTO** works best when:
- Dashboard columns are fixed;
- APIs require a strict typed contract;
- Formatting or display logic attaches naturally.

**Tuple** works best when:
- Users pick metrics dynamically;
- Query builders need flexible aliases;
- Reporting avoids creating DTO classes for every combination.

When returning metrics over a public API, usually map `Tuple` into a response DTO rather than serializing `Tuple` directly to JSON.

## 11. GROUP BY: aggregating by group

When aggregating per `Category`, distinguish:
- Whole-set aggregate: one metric row overall;
- Grouped aggregate: one result row per group.

### 11.1. Grouping by categoryId and categoryName

To preserve products **without a Category**, use **`LEFT JOIN`**.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<Product> p = cq.from(Product.class);
Join<Product, Category> c =
    p.join("category", JoinType.LEFT);

Path<Long> categoryId = c.get("id");
Path<String> categoryName = c.get("name");
Expression<Long> count = cb.count(p);
Expression<BigDecimal> totalPrice =
    cb.sum(p.<BigDecimal>get("price"));

cq.multiselect(
    categoryId.alias("categoryId"),
    categoryName.alias("categoryName"),
    count.alias("productCount"),
    totalPrice.alias("totalPrice")
)
.groupBy(categoryId, categoryName)
.orderBy(cb.asc(categoryName));

List<Tuple> report = em.createQuery(cq).getResultList();
~~~

Reading results:

~~~java
for (Tuple row : report) {
    Long id = row.get("categoryId", Long.class);
    String name = row.get("categoryName", String.class);
    Long number = row.get("productCount", Long.class);
    BigDecimal total = row.get("totalPrice", BigDecimal.class);

    System.out.println(
        (name == null ? "(Uncategorized)" : name)
        + " / " + number
        + " / " + total
    );
}
~~~

Logical result from sample data:

| Category | Product count | Total price |
|---|---:|---:|
| Electronics | 3 | 15.850.000 |
| Furniture | 2 | 3.450.000 |
| NULL (uncategorized) | 2 | 100.000 |

Do not assume row ordering from this table; where NULL `CategoryName` sorts varies by DB unless NULL ordering is handled explicitly.

### 11.2. Why must non-aggregate SELECT fields appear in GROUP BY?

In SELECT we have:
- `categoryId`;
- `categoryName`;
- `COUNT(Product)`;
- `SUM(price)`.

In grouped aggregate queries, selected expressions **not inside aggregates** must align with grouping keys per JPQL and SQL rules. Here both `categoryId` and `categoryName` are passed to `groupBy`.

Grouping solely by category name risks collapsing two distinct `Category` IDs that share a name. **Grouping by identity (ID) plus display name** keeps the report accurate per category entity.

### 11.3. LEFT JOIN matters here

Switching to:

~~~java
Join<Product, Category> c =
    p.join("category", JoinType.INNER);
~~~

drops P05 and P06 (which lack a `Category`) before grouping. The report would show only Electronics and Furniture, losing the "Uncategorized" group.

That is not a bug in `CriteriaBuilder.count` — it is the effect of **join type**.

### 11.4. GROUP BY NULL

Under `LEFT JOIN`, products without a `Category` have NULL in `c.id` and `c.name`. Grouping by those fields collapses them into one NULL group. Because the group still contains 2 product rows, `count(p) = 2`; `SUM(price)` ignores P05's NULL price and adds P06's 100.000.

If every product in the uncategorized group had a NULL price, **`SUM(price)`** for that group would be NULL unless `COALESCE` is applied in SELECT.

### 11.5. GROUP BY does not automatically exclude soft-deleted rows

In the query above, every `Product` is included because there is no `WHERE`. If the domain uses soft deletes, add:

~~~java
cq.where(cb.isNull(p.get("deletedAt")));
~~~

before execution. This filters rows **prior to grouping**, rather than being part of `GROUP BY`.

### 11.6. GROUP BY is not DISTINCT

- **distinct(true)** removes duplicate result rows across selected columns;
- **groupBy(...)** partitions source rows into groups to compute aggregates;
- **countDistinct(...)** counts distinct values within a set or group.

The three concepts relate yet cannot be swapped arbitrarily.

## 12. HAVING: filtering groups by aggregate

`WHERE` applies to **source rows** before grouping; `HAVING` applies to **computed groups** afterward.

Example returning only categories with **more than 2 Products**:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<Product> p = cq.from(Product.class);
Join<Product, Category> c =
    p.join("category", JoinType.LEFT);

Path<Long> categoryId = c.get("id");
Path<String> categoryName = c.get("name");
Expression<Long> count = cb.count(p);

cq.multiselect(
    categoryId.alias("categoryId"),
    categoryName.alias("categoryName"),
    count.alias("productCount")
)
.groupBy(categoryId, categoryName)
.having(cb.gt(count, 2L));

List<Tuple> rows = em.createQuery(cq).getResultList();
~~~

In our dataset, Electronics has 3 products and survives; Furniture and the NULL group each have 2 and are excluded.

### 12.1. Never put aggregate predicates in WHERE

Wrong intent:

~~~java
cq.where(cb.gt(cb.count(p), 2L));
~~~

`WHERE` is not the proper place to filter `COUNT` after `GROUP BY`. Use:

~~~java
cq.having(cb.gt(cb.count(p), 2L));
~~~

Keep pre-grouping row filters in `WHERE` and post-grouping aggregate filters in `HAVING`.

### 12.2. Using WHERE and HAVING together

Requirement: among **active Products**, find categories having **at least two active Products**.

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Product> p = cq.from(Product.class);
Join<Product, Category> c =
    p.join("category", JoinType.LEFT);

Path<Long> categoryId = c.get("id");
Path<String> categoryName = c.get("name");
Expression<Long> number = cb.count(p);

cq.multiselect(
    categoryId.alias("categoryId"),
    categoryName.alias("categoryName"),
    number.alias("activeCount")
)
.where(cb.isTrue(p.get("active")))
.groupBy(categoryId, categoryName)
.having(cb.ge(number, 2L));
~~~

First `WHERE` removes inactive products (P04, P07), then grouping produces:
- Electronics: P01/P02 → 2;
- Furniture: P03 → 1;
- NULL: P05/P06 → 2.

`HAVING` retains Electronics and NULL, dropping Furniture.

### 12.3. Grouped queries can return zero rows

If `HAVING` asks for **count > 100** on a small dataset, the query returns an **empty `List<Tuple>`**, not a `Tuple` with count = 0. This contrasts with an ungrouped total `COUNT`, which returns a single row holding 0 when source rows are absent.

Accordingly, **getResultList()** is usually right for `GROUP BY`/`HAVING`; **getSingleResult()** fits only when query semantics strictly guarantee one group.

### 12.4. HAVING on a sum

~~~java
Expression<BigDecimal> total =
    cb.sum(p.<BigDecimal>get("price"));

cq.having(cb.greaterThan(
    total, new BigDecimal("1000000.00")
));
~~~

This keeps only groups whose `SUM(price)` exceeds 1,000,000. If a group's `SUM` is NULL, comparing against the threshold evaluates to UNKNOWN and excludes the group; if business rules treat NULL `SUM` as 0, apply `COALESCE` explicitly.

## 13. JOIN and DISTINCT: when one entity appears multiple times

Aggregate reports often go wrong not from `COUNT`, but from **JOINs multiplying rows**. Suppose `Category` has a `products` collection:

~~~java
@OneToMany(mappedBy = "category")
private List<Product> products = new ArrayList<>();
~~~

and the query writes:

~~~java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Category> c = cq.from(Category.class);
Join<Category, Product> p = c.join("products", JoinType.INNER);

cq.select(cb.count(c));
~~~

`COUNT(c)` counts **joined rows**: Electronics has three products and Furniture has two, so `count(c) = 5`, **not two categories**. To count distinct categories having at least one product:

~~~java
cq.select(cb.countDistinct(c.get("id")));
~~~

which yields 2.

### 13.1. LEFT JOIN and COUNT(child)

To list categories including empty ones:

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Category> c = cq.from(Category.class);
Join<Category, Product> p = c.join("products", JoinType.LEFT);

cq.multiselect(
    c.get("id").alias("categoryId"),
    c.get("name").alias("categoryName"),
    cb.count(p).alias("productCount")
)
.groupBy(c.get("id"), c.get("name"));
~~~

For an empty `Category`, `LEFT JOIN` keeps one `Category` row with NULL child columns. **`COUNT(p)` = 0**, whereas **`COUNT(c)`** would be 1 for that group. When counting children, pass the joined child into `COUNT`.

### 13.2. Starting root determines which side keeps zeros

- Starting from **Product** and `LEFT JOIN Category`: retains the "uncategorized" group (P05/P06), omits empty categories.
- Starting from **Category** and `LEFT JOIN Products`: retains empty categories with count 0, omits uncategorized products.

Choosing the **`Root`** determines the domain of rows prior to grouping.

### 13.3. DISTINCT is not GROUP BY

Example:

~~~java
CriteriaQuery<Category> cq = cb.createQuery(Category.class);
Root<Category> c = cq.from(Category.class);
Join<Category, Product> p = c.join("products", JoinType.INNER);

cq.select(c).distinct(true);
~~~

`DISTINCT` here requests distinct `Category` entities in the result. With a `Tuple` of `(CategoryName, SKU)`, `DISTINCT` only deduplicates matching **`(Name, SKU)`** pairs; three Electronics SKUs remain three distinct rows. Getting one row per `Category` with a `COUNT` requires `GROUP BY`.

Do not rely on the persistence context identity map to assume a `List` returned from a to-many `JOIN` cannot repeat the same managed entity reference. Specifying deduplication explicitly belongs in the query.

### 13.4. Never use fetch join to compute COUNT

**join()** filters or groups associations. **fetch()** hydrates object graphs during entity selection; putting a fetch join into an aggregate count query is improper and causes errors or wasted SQL. For metrics queries, use scalar/DTO/Tuple selections with ordinary joins.

## 14. DTOs pulling fields from multiple entities

Suppose a product card needs ID, Name, Price, and `CategoryName`:

~~~java
public record ProductWithCategory(
    Long id,
    String name,
    BigDecimal price,
    String categoryName
) {}
~~~

Projection:

~~~java
CriteriaQuery<ProductWithCategory> cq =
    cb.createQuery(ProductWithCategory.class);

Root<Product> p = cq.from(Product.class);
Join<Product, Category> c =
    p.join("category", JoinType.LEFT);

cq.select(cb.construct(
    ProductWithCategory.class,
    p.get("id"),
    p.get("name"),
    p.get("price"),
    c.get("name")
))
.where(cb.isNull(p.get("deletedAt")))
.orderBy(cb.asc(p.get("sku")));
~~~

**LEFT JOIN** preserves P05 and P06 with a `NULL` `categoryName`. Using `INNER JOIN` would silently drop both products even though the DTO permits a nullable `String categoryName`.

### 14.1. Think carefully before placing entities inside DTOs

A DTO constructor could accept a `Category` entity, yet returning it across API layers pulls in persistence lifecycle, lazy associations, and serialization pitfalls. When the UI only needs a name, select scalar **`c.get("name")`**. A DTO wrapper does not disable lazy loading on an embedded entity.

### 14.2. Never perform I/O inside a DTO constructor

DTO constructors should only assign projected values. If a constructor calls repositories, remote services, or lazy getters, multi-row queries will trigger N+1 round trips or unexpected side effects. Run complex enrichment separately in batch.

## 15. Grouped aggregate DTOs

Fixed reports can use a dedicated record:

~~~java
public record CategorySummary(
    Long categoryId,
    String categoryName,
    Long productCount,
    BigDecimal totalPrice
) {}
~~~

And:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<CategorySummary> cq =
    cb.createQuery(CategorySummary.class);

Root<Product> p = cq.from(Product.class);
Join<Product, Category> c =
    p.join("category", JoinType.LEFT);

Path<Long> categoryId = c.get("id");
Path<String> categoryName = c.get("name");
Expression<Long> count = cb.count(p);
Expression<BigDecimal> total =
    cb.sum(p.<BigDecimal>get("price"));

cq.select(cb.construct(
    CategorySummary.class,
    categoryId,
    categoryName,
    count,
    total
))
.groupBy(categoryId, categoryName)
.orderBy(cb.asc(categoryName));

List<CategorySummary> summaries =
    em.createQuery(cq).getResultList();
~~~

There is no requirement that "aggregates must return `Tuple`". **Constructor projections** combine cleanly with `COUNT`/`SUM` and `GROUP BY`.

To keep only groups with count >= 2:

~~~java
cq.having(cb.ge(count, 2L));
~~~

For soft deletes or active filters, add `WHERE` to restrict which source rows enter grouping.

### 15.1. Groups with a NULL sum

If all products in a group have NULL prices, `SUM(price)` returns NULL, making `DTO.totalPrice` (`BigDecimal`) null. When a report requires 0 instead, replace `total` with:

~~~java
Expression<BigDecimal> displayedTotal =
    cb.coalesce(total, BigDecimal.ZERO);
~~~

This reflects report semantics, not a universal rule equating all NULLs to zero.

### 15.2. Never group by name when entity identity matters

Two categories with distinct IDs can share a name. Grouping solely by `c.name` merges both groups. When the intent is one row per **`Category` entity**, group by both `categoryId` and `categoryName`.

## 16. Multiselect depends on CriteriaQuery result type

The exact same selection expressions behave differently depending on query type:

| Result type | Suggested call | Row returned |
|---|---|---|
| `CriteriaQuery<Product>` | `cq.select(root)` | `Product` entity |
| `CriteriaQuery<Long>` | `cq.select(cb.count(root))` | `Long` scalar |
| `CriteriaQuery<Tuple>` | `cq.multiselect(...)` | `Tuple` |
| `CriteriaQuery<Object[]>` | `cq.multiselect(...)` | `Object[]` |
| `CriteriaQuery<ProductCard>` | `cq.select(cb.construct(...))` | `ProductCard` DTO |

When `CriteriaQuery` targets a user-defined class and `multiselect` matches a constructor, the JPA spec defines object construction rules. Still, **`cb.construct(ProductCard.class, ...)`** states the intent more clearly.

### 16.1. Avoid Object result types when shape is known

`CriteriaQuery<Object>` with multiple selections follows shape-dependent scalar/array return rules. When callers expect a fixed type, declare a concrete `CriteriaQuery<T>` to reduce casting and runtime ambiguity.

### 16.2. Nested compound selections have limits

Never assume:

~~~java
cq.multiselect(
    cb.tuple(p.get("id"), p.get("name")),
    p.get("price")
);
~~~

is a portable way to build a `Tuple` nested inside another `Tuple` or `Object[]`. JPA places limits on nested tuple- or array-valued compound selections. If nested structures are needed, project flat scalars and assemble Java objects afterward, or design an appropriate DTO.

### 16.3. Selection aliases must be unique

~~~java
cq.multiselect(
    p.get("sku").alias("value"),
    p.get("name").alias("value")
);
~~~

Reusing the same alias in a compound selection is invalid. Assign meaningful names like `sku` and `productName`, and read from `Tuple` using the exact defined aliases.

## 17. Aggregating with NULLs and empty row sets

Across the sample dataset:

| Aggregate | Result | Notes |
|---|---:|---|
| `COUNT(p)` | 7 | Counts `Product` rows |
| `COUNT(p.price)` | 6 | Skips the product with NULL price |
| `COUNT DISTINCT price` | 6 | Six distinct non-NULL price levels |
| `SUM(price)` | 19.400.000 | Ignores NULL |
| `AVG(price)` | ~3.233.333,33 | Divides across 6 non-NULL values |
| `MIN(price)` | 100.000 | Lowest known price |
| `MAX(price)` | 12.000.000 | Highest price |
| `SUM(stockQuantity)` | 40 | One product has NULL stock |
| `COUNT(p) WHERE active` | 5 | Includes P05 with NULL price |
| `SUM(price) WHERE active` | 13.400.000 | P05 contributes nothing to `SUM` |

When `WHERE` matches zero rows without `GROUP BY`:
- `COUNT` returns 0;
- `SUM`/`AVG`/`MIN`/`MAX` return NULL;
- the aggregate query still returns one row.

With `GROUP BY` and zero matching groups, **`getResultList()`** returns an empty list. Never call `getSingleResult()` blindly on grouped queries that might return empty results.

### 17.1. Two different AVG behaviors

~~~java
cb.avg(p.<BigDecimal>get("price"))
~~~

averages known prices only. By contrast:

~~~java
cb.avg(cb.coalesce(
    p.<BigDecimal>get("price"), BigDecimal.ZERO
))
~~~

treats NULL prices as zero, changing the denominator. Both answer different business questions; never insert `coalesce` merely to avoid null without clarifying statistical meaning.

## 18. Dynamic reports: Tuple and whitelisted columns

An internal reporting tool may let users select any subset of SKU, Name, Price, or CategoryName. Because column count varies, **`Tuple` with aliases** is far cleaner than writing DTO classes for every combination.

### 18.1. Restrict selectable columns

Never accept an arbitrary property name from an HTTP request and pass it straight into:

~~~java
p.get(request.getColumnName());
~~~

Criteria API structures queries cleanly, yet it does not authorize which fields users may view. Maintain a controlled column whitelist:

~~~java
public enum ReportColumn {
    SKU,
    NAME,
    PRICE,
    CATEGORY_NAME
}
~~~

### 18.2. Constructing aliased selections

~~~java
public List<Tuple> buildReport(
        EntityManager em,
        List<ReportColumn> requestedColumns) {

    if (requestedColumns == null || requestedColumns.isEmpty()) {
        throw new IllegalArgumentException("Columns must be selected");
    }

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Tuple> cq = cb.createTupleQuery();
    Root<Product> p = cq.from(Product.class);

    List<Selection<?>> selections = new ArrayList<>();
    Join<Product, Category> category = null;

    for (ReportColumn column : requestedColumns) {
        switch (column) {
            case SKU ->
                selections.add(p.get("sku").alias("sku"));

            case NAME ->
                selections.add(p.get("name").alias("name"));

            case PRICE ->
                selections.add(p.get("price").alias("price"));

            case CATEGORY_NAME -> {
                if (category == null) {
                    category = p.join(
                        "category", JoinType.LEFT);
                }

                selections.add(
                    category.get("name").alias("categoryName")
                );
            }
        }
    }

    cq.multiselect(selections)
      .where(cb.isNull(p.get("deletedAt")))
      .orderBy(cb.asc(p.get("id")));

    return em.createQuery(cq)
             .setMaxResults(1000)
             .getResultList();
}
~~~

**requestedColumns** should be deduplicated before building the query because two selections sharing the same alias are invalid. Switch arrow syntax requires a supporting Java version, or use a classic switch statement.

### 18.3. Reading Tuple columns

~~~java
for (Tuple row : rows) {
    for (TupleElement<?> element : row.getElements()) {
        String alias = element.getAlias();
        Object value = row.get(element);
        System.out.println(alias + " = " + value);
    }
}
~~~

When exporting CSV/JSON:
- Define column ordering and display headers;
- Escape CSV/JSON output properly;
- Format `BigDecimal`/`Instant` according to locale, timezone, and business rules;
- Bound maximum returned rows;
- Keep sensitive fields out of the whitelist;
- Avoid exposing raw `Tuple` objects as a public API contract.

### 18.4. Dynamic aggregate reports need an explicit grain

If a user picks `CategoryName` and `COUNT(Product)`, the query must group by `Category`. Adding `SKU` changes the grain to one row per `Product`, no longer per `Category`.

Query builders must know the report **grain** — one row per Product, Category, day, or month — rather than tossing `COUNT` into `multiselect` without `GROUP BY`.

## 19. CASE, COALESCE, and computed expressions in Selection

Criteria selections need not be plain `Path`s to stored fields; they can be computed `Expression`s.

### 19.1. Stock status labels

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Product> p = cq.from(Product.class);

Expression<String> stockState = cb.<String>selectCase()
    .when(
        cb.isNull(p.get("stockQuantity")),
        "UNKNOWN"
    )
    .when(
        cb.equal(p.get("stockQuantity"), 0),
        "OUT_OF_STOCK"
    )
    .otherwise("IN_STOCK");

cq.multiselect(
    p.get("sku").alias("sku"),
    stockState.alias("stockState")
);
~~~

For P05 (`stock` NULL), `stockState` is `UNKNOWN`; for P04 (`stock` 0), `OUT_OF_STOCK`; products with positive stock produce `IN_STOCK`.

This convention is specific to the example. If bad data produced negative `stockQuantity`, the `CASE` above would also classify it as `IN_STOCK`, so domain validation or an explicit negative branch is needed if invalid states can occur.

### 19.2. Fallback display value for NULL

~~~java
Expression<BigDecimal> displayPrice =
    cb.coalesce(
        p.<BigDecimal>get("price"),
        BigDecimal.ZERO
    );
~~~

When used in a DTO or `Tuple`, `displayPrice` becomes 0 if `price` is NULL. **The database value remains NULL.** Never confuse this expression with a migration or entity update.

If NULL means "unquoted", showing 0 can mislead users badly. A DTO keeping a nullable `price` alongside a `priceAvailable` flag can communicate better.

### 19.3. Expression types govern constructor signatures

Result types:
- `COUNT` → `Long`;
- Numeric `AVG` → `Double`;
- `BigDecimal` `SUM` → `BigDecimal`;
- `COALESCE(price, BigDecimal.ZERO)` → `BigDecimal`;
- `CASE` returning `String` branches → `String`.

DTO constructors must match the **expression's return type**, not merely the original source field type.

### 19.4. BigDecimal average with explicit rounding

Monetary reports need clear policy. Select `BigDecimal` `SUM` and non-null `COUNT`, then divide in Java:

~~~java
static BigDecimal averagePrice(
        BigDecimal total, Long nonNullCount) {

    if (total == null || nonNullCount == null
            || nonNullCount == 0L) {
        return null;
    }

    return total.divide(
        BigDecimal.valueOf(nonNullCount),
        2,
        RoundingMode.HALF_UP
    );
}
~~~

`RoundingMode.HALF_UP` and scale 2 are illustrative; accounting rules may differ. Never pass `Double` from `AVG` directly as a policy-rounded monetary figure without controlled conversion.

## 20. Paginating DTOs with a separate COUNT query

A paginated screen typically requires:
1. Current page items: **`List<ProductCard>`**;
2. Total matching products: **`Long`**.

### 20.1. Page data query

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ProductCard> dataQuery =
    cb.createQuery(ProductCard.class);

Root<Product> p = dataQuery.from(Product.class);

List<Predicate> filters = new ArrayList<>();
filters.add(cb.isNull(p.get("deletedAt")));

if (minimumPrice != null) {
    filters.add(cb.greaterThanOrEqualTo(
        p.get("price"), minimumPrice));
}

dataQuery.select(cb.construct(
    ProductCard.class,
    p.get("id"),
    p.get("sku"),
    p.get("name"),
    p.get("price")
))
.where(cb.and(filters.toArray(new Predicate[0])))
.orderBy(cb.asc(p.get("id")));

List<ProductCard> page =
    em.createQuery(dataQuery)
      .setFirstResult(offset)
      .setMaxResults(pageSize)
      .getResultList();
~~~

### 20.2. Total count query

~~~java
CriteriaQuery<Long> countQuery = cb.createQuery(Long.class);
Root<Product> countRoot = countQuery.from(Product.class);

List<Predicate> countFilters = new ArrayList<>();
countFilters.add(
    cb.isNull(countRoot.get("deletedAt")));

if (minimumPrice != null) {
    countFilters.add(cb.greaterThanOrEqualTo(
        countRoot.get("price"), minimumPrice));
}

countQuery.select(cb.count(countRoot))
          .where(cb.and(
              countFilters.toArray(new Predicate[0])
          ));

Long total = em.createQuery(countQuery).getSingleResult();
~~~

Never treat **page.size()** as the total count; that counts only rows on the current page.

### 20.3. Do not share a Root across two CriteriaQueries

`Root`, `Join`, and `Predicate` belong to the query tree where they were built. Never pass `dataQuery`'s root `p` into `countQuery`. Create a fresh `Root` and rebuild matching predicates through a helper accepting `CriteriaBuilder` and the active `Root`.

When a to-many `JOIN` creates multiple rows per `Product`, `countRoot` may need **`countDistinct(countRoot.get("id"))`** to align with the data query's unique-product semantics.

### 20.4. ORDER BY and timing between two queries

For stable pagination, specify a deterministic sort such as `name` followed by `id` as tie-breaker. The count query does not need `ORDER BY`.

Two separate queries may observe slightly different datasets if concurrent transactions commit changes and isolation allows. Criteria does not automatically wrap both queries in one snapshot; strict cross-query consistency requires transaction/isolation or snapshot design.

## 21. Spring Data JPA: distinguishing Specifications and projections

In Spring Data JPA, a `Specification` typically constructs `Predicate`s:

~~~java
Specification<Product> activeProducts =
    (root, query, cb) -> cb.and(
        cb.isTrue(root.get("active")),
        cb.isNull(root.get("deletedAt"))
    );
~~~

Repository:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long>,
                JpaSpecificationExecutor<Product> {
}
~~~

Invocation:

~~~java
Page<Product> products =
    repository.findAll(activeProducts, pageable);
~~~

This standard API returns **`Product` entities**, not automatically `Tuple` or `CategorySummary`. Other projection mechanisms vary by Spring Data version and API.

For complex reports involving aggregates and `GROUP BY`, a **custom repository** using `EntityManager` with `CriteriaQuery<CategorySummary>` or `CriteriaQuery<Tuple>` is often clearer.

### 21.1. Read-only transactions do not change result types

~~~java
@Transactional(readOnly = true)
public List<ProductCard> listCards() {
    // Runs CriteriaQuery<ProductCard>.
}
~~~

The result remains a DTO. Running `CriteriaQuery<Product>` inside a read-only transaction still returns entity selections managed in the persistence context; `readOnly` never converts entities into DTOs.

### 21.2. Do not mistake Criteria reads for business mutations

Criteria `SELECT` reads data; updating a `Product` requires an active transaction over a managed `Product` or appropriate bulk DML. Never mutate a DTO expecting Spring Data to flush DTO changes back to the table.

## 22. Performance, entity management, and report accuracy

### 22.1. DTOs usually suit read-only APIs

When displaying 20 products needing just 4 columns, selecting a DTO helps:
- Shrink columns transferred from the database;
- Skip hydrating full `Product` entities unnecessarily;
- Reduce lazy graphs vulnerable to accidental traversal;
- Avoid exposing internal fields;
- Keep fewer managed entities in the persistence context.

Still, DTOs are not automatically faster than every entity query: a DTO projection with complex `JOIN`s and `GROUP BY` can consume far more DB resources than a well-indexed entity lookup.

### 22.2. N+1 still happens if a DTO contains an entity

~~~java
cb.construct(
    WrapperDto.class,
    p,
    p.get("sku")
)
~~~

If `WrapperDto` holds the `Product` entity itself and code later calls `p.getCategory().getName()` over hundreds of items, lazy-loading N+1 still occurs. When only `CategoryName` is needed, project scalar **`c.get("name")`** through an appropriate `JOIN`.

### 22.3. To-many JOINs can corrupt SUM too

Suppose a `Product` has:
- 3 Tags;
- 4 Promotions.

Joining both collections creates **3 × 4 = 12 intermediate SQL rows** for one `Product`.

Running `SUM(Product.price)` across those rows **adds that same Product's price 12 times**. `COUNT DISTINCT` on Product ID fixes entity counts, yet **it does not automatically fix `SUM`**.

Never reach mechanically for `SUM(DISTINCT price)`: two distinct products with the same price collapse wrongly. Fix the query grain instead:
- Query at the `Product` grain without unnecessary to-many joins;
- Use `EXISTS` when merely checking existence of related items;
- Pre-aggregate prior to joining when dialect/schema permits;
- Split reports into focused queries;
- Design an appropriate read model.

### 22.4. Aggregates do not replace business rules

A `Product` with a NULL price might mean "awaiting pricing", not zero. SQL aggregate semantics dictate **`SUM` skips NULL**, **`COUNT(price)` skips NULL**, and **`AVG(price)` skips NULL**. If a report requires "estimated value including unpriced items", define an explicit formula rather than blindly treating NULL prices as 0.

### 22.5. Apply WHERE before computing aggregates

~~~java
cq.where(
    cb.isTrue(p.get("active")),
    cb.isNull(p.get("deletedAt"))
);
~~~

If a report covers only active items, place those predicates in `WHERE` before grouping. A report covering delivered orders needs its own predicates. Never label a filtered aggregate as a database-wide total.

### 22.6. Indexes and actual SQL

Queries grouping by `category_id`, filtering `active`/`deletedAt`, or sorting by `price` use different database access paths. Inspect provider-generated SQL and run `EXPLAIN`/`EXPLAIN ANALYZE`.

Enabling query statistics helps spot:
- Overly wide row returns;
- Cardinality explosions from `JOIN`s;
- Memory-heavy sorts/hash aggregates;
- Unused indexes;
- Lazy N+1 bursts;
- Count queries slower than data queries.

Criteria is a query construction API, **not a guarantee of an optimal SQL plan**.

### 22.7. Multi-query reports require snapshot consistency

If a screen executes:
1. Count Products;
2. Sum Prices;
3. Group by Category;

concurrent inserts/updates can cause the three numbers to reflect different moments depending on transaction isolation. Combining same-grain metrics into one `Tuple` aggregate query cuts statement count, yet cannot guarantee cross-query consistency when a dashboard runs several queries under concurrent writes.

For point-in-time reporting accuracy, arrange snapshot isolation, read replicas appropriately, or a dedicated ETL/read model.

### 22.8. Mandatory tenant and authorization filters must never be dropped

Suppose the domain includes `Product.tenantId`. Read-model queries must include:

~~~java
cb.equal(p.get("tenantId"), authorizedTenantId)
~~~

alongside soft-delete predicates, with **`authorizedTenantId` verified by server authentication**, never trusted blindly from arbitrary request parameters.

Projecting a DTO to restrict returned columns **does not replace row-level authorization**. Query builders must apply mandatory security filters consistently across entity queries, DTO queries, count queries, and aggregate reports.

## 23. Common mistakes when choosing result types

| Symptom | Likely cause | Fix |
|---|---|---|
| Expected `Product` but got scalar | `CriteriaQuery<Product>` with `select(price)` | Match `CriteriaQuery` type to selection |
| `ClassCastException` reading `Object[]` | Wrong index or type cast | Use DTO or `Tuple` aliases |
| `Tuple.get("price")` fails | Missing or mismatched alias | Assign explicit aliases and match exact names |
| `Tuple.get(alias, Class)` fails | Incompatible runtime type | Verify expression/aggregate return type |
| Duplicate alias in `multiselect` | Multiple fields share an alias | Make aliases unique |
| DTO constructor not found | Wrong field count, order, or types | Align constructor with selections |
| Editing DTO saves nothing | DTO is not a JPA entity | Load managed entity or execute update command |
| `COUNT` returns `Long`, code casts `Integer` | JPA `COUNT` returns `Long` | Use `Long` |
| `AVG` returns `Double` instead of `BigDecimal` | JPA numeric `AVG` semantics | Expect `Double` or divide `SUM`/`COUNT` |
| Empty `SUM` returns null | Zero non-NULL values | Apply `COALESCE` when business wants zero |
| `COUNT(price)` < `COUNT(Product)` | `price` contains NULLs | Use `count(root)` for row counts |
| `GROUP BY` query returns zero rows | No groups or `HAVING` filtered all out | Use `getResultList()` and handle empty list |
| `GROUP BY` selects ungrouped field | Non-aggregate expression omitted from `groupBy` | Group all non-aggregate expressions |
| `COUNT(Category)` inflated | To-many `JOIN` duplicates rows | Use `countDistinct(identity)` when counting unique roots |
| `SUM(price)` inflated | Joining multiple collections | Aggregate at right grain before joining |
| NULL category disappears | `INNER JOIN` or implicit join | Use `LEFT JOIN` to preserve uncategorized rows |
| Empty `Category` missing from report | Query starts from `Product` | Start from `Category` + `LEFT JOIN Product` |
| Empty `Category` shows `COUNT` = 1 | Calling `count(parent)` over `LEFT JOIN` | Count `count(child)` |
| Repeated output rows | `multiselect` across multi-row join | Apply `DISTINCT` or proper `GROUP BY` |
| Null passed to primitive constructor parameter | Nullable projected column | Use wrapper reference type and handle NULL |
| Total count equals `page.size()` | Measuring current page size instead of total | Run a separate count `CriteriaQuery` |
| Count query reuses data query's `Root` | `Root` tied to original query tree | Instantiate fresh `Root`/`Predicate` per query |
| Aggregate report omits tenant filter | Missing security predicate in report | Reuse explicit tenant policy filter |
| N+1 iterating DTOs | DTO embeds an entity and accesses lazy getters | Project scalar/joined columns directly |
| Criteria fails due to path mismatch | String typo or wrong generic witness | Use typed paths or static metamodel |
| Duplicate DTOs with same ID | DTO lacks entity identity map | Inspect join shape, distinctness, and grain |
| Empty result fails on `getSingleResult()` | Query does not guarantee one row | Use `getResultList()` or handle `NoResultException` |
| Slow aggregate report | Full scan, missing indexes, excess joins | Inspect SQL plans, read models, indexes |
| `ORDER BY` NULL placement varies across DBs | NULL ordering depends on dialect | Use `CASE` ordering or dialect features |

### 23.1. Where do errors surface?

Failures can occur at multiple stages:
- Building Criteria selections (duplicate aliases);
- Calling `EntityManager.createQuery` (invalid query structure);
- Executing the query (constructor/type mismatch, SQL dialect errors);
- Reading `Tuple`/`Object[]` (wrong alias or cast);
- Serializing responses (DTO holding lazy entities);
- Business updates (mistaking DTO for managed entity).

Never assume a report is right just because it throws no exception: a bad `GROUP BY` grain or row-multiplied `COUNT` yields valid SQL numbers that are semantically wrong.

### 23.2. Diagnostic checklist

1. Do **`CriteriaQuery<T>`** and `Selection<T>` share the same type?
2. Is the query returning entity, scalar, DTO, `Tuple`, or `Object[]`?
3. Does the DTO constructor match argument count, types, and order?
4. Are there duplicate aliases or alias mismatches?
5. Are `JOIN` types and cardinalities right?
6. Are all non-aggregate selected columns included in `groupBy`?
7. Are row filters in `WHERE` and group filters in `HAVING`?
8. Do `COUNT(root)`, `COUNT(child)`, and `COUNT(field)` match intent?
9. Could NULL inputs turn `sum`/`avg`/`min`/`max` into null?
10. Are authorization, soft-delete, and pagination boundaries enforced?

## 24. Integration tests for each selection type

Examples assume JUnit 5, an active `EntityManager` inside a test transaction, and the `Product`/`Category` entities from section 2. Isolate test fixtures per test or maintain clean setup so tests never interfere with each other.

### 24.1. Entity selection returns managed instances

~~~java
@Test
void entityProjectionIsManaged() {
    Product product = new Product(
        "TEST-P01",
        "Keyboard",
        new BigDecimal("500000.00"),
        5,
        true,
        null
    );

    em.persist(product);
    em.flush();

    Long id = product.getId();
    em.clear();

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Product> cq = cb.createQuery(Product.class);
    Root<Product> p = cq.from(Product.class);

    cq.select(p)
      .where(cb.equal(p.get("id"), id));

    Product loaded = em.createQuery(cq).getSingleResult();

    assertTrue(em.contains(loaded));
    assertEquals(id, loaded.getId());
}
~~~

### 24.2. DTO selection is not an entity

~~~java
@Test
void dtoProjectionContainsSelectedValues() {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<ProductCard> cq =
        cb.createQuery(ProductCard.class);

    Root<Product> p = cq.from(Product.class);

    cq.select(cb.construct(
        ProductCard.class,
        p.get("id"),
        p.get("sku"),
        p.get("name"),
        p.get("price")
    ))
    .where(cb.equal(p.get("sku"), "TEST-P01"));

    ProductCard card = em.createQuery(cq).getSingleResult();

    assertEquals("TEST-P01", card.sku());
    assertEquals("Keyboard", card.name());

    // Never call em.contains(card): DTO is not an entity.
}
~~~

This test assumes fixture `TEST-P01` exists. **`EntityManager.contains` accepts only entities** — never pass a DTO to check persistence status.

### 24.3. Tuple reads aliases accurately

~~~java
@Test
void tupleProjectionReadsByAlias() {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Tuple> cq = cb.createTupleQuery();

    Root<Product> p = cq.from(Product.class);
    cq.multiselect(
        p.get("sku").alias("sku"),
        p.get("price").alias("price")
    )
    .where(cb.equal(p.get("sku"), "TEST-P01"));

    Tuple row = em.createQuery(cq).getSingleResult();

    assertEquals("TEST-P01", row.get("sku", String.class));
    assertEquals(
        new BigDecimal("500000.00"),
        row.get("price", BigDecimal.class)
    );
}
~~~

`BigDecimal` maps to `NUMERIC(19,2)`; stored/read scale formatting depends on data and mapping, so when comparing numeric value rather than exact scale, use `compareTo` per test requirements.

### 24.4. COUNT on nullable field vs COUNT entity

~~~java
@Test
void countIgnoresNullPriceButCountRootDoesNot() {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Tuple> cq = cb.createTupleQuery();
    Root<Product> p = cq.from(Product.class);

    cq.multiselect(
        cb.count(p).alias("allCount"),
        cb.count(p.get("price")).alias("pricedCount")
    );

    Tuple row = em.createQuery(cq).getSingleResult();

    assertTrue(
        row.get("allCount", Long.class)
            >= row.get("pricedCount", Long.class)
    );
}
~~~

This verifies the invariant that `COUNT(root)` is never smaller than `COUNT(nullable field)`. To assert exact figures, seed a dedicated fixture with one NULL-price `Product` and assert exact expected counts.

### 24.5. Aggregating with GROUP BY and HAVING

Seed one `Category` with three products and another with one product. Run a `GROUP BY Category ID/Name` query with `HAVING count >= 2`. Assert the larger group survives and the smaller disappears. Add an uncategorized product and test `LEFT JOIN` to observe the NULL group when starting from `Product`.

### 24.6. COUNT with to-many JOIN

Seed a `Category` with three `Product`s, then run:
- `count(category)` via `JOIN`;
- `countDistinct(category.id)`;
- `count(product)` via `JOIN`.

Expect `count(category)` over the joined rows to equal 3, `countDistinct(category.id)` to equal 1, and `count(product)` to equal 3. This proves **joined row count differs from distinct root entity count**.

### 24.7. Empty aggregate results

Build a query with `WHERE sku =` nonexistent value:
- `Count(Product)` = 0L;
- `Sum(price)` = null;
- `GROUP BY Category` after `WHERE` → empty `List<Tuple>`.

Verify this in tests so services never call `getSingleResult()` on a grouped report that may return zero groups.

### 24.8. Round-trip verification against real providers

Relying on entities already cached in the persistence context can mask query bugs or DB mismatches. After fixture setup, call **`em.flush(); em.clear()`** so queries load from a clean context instead of stale cached instances. Note that this is a test-setup technique, not a transaction commit.

For monetary precision, NULL behavior, and dialect-specific functions, run integration tests against the production database engine whenever possible rather than relying solely on unit tests mocking Criteria expressions.

## 25. Practice exercises

Exercises build upon `Product`, `Category`, and section 2's sample dataset unless noted otherwise. Write Criteria API code or explain exact result shapes — not merely equivalent JPQL.

### Exercise 1. Selecting active entities

Write a `CriteriaQuery<Product>` returning products where `active = true` and `deletedAt IS NULL`, ordered by `SKU`. Return `List<Product>`.

Explain:
- Why `Root<Product>` and result type `Product` match here?
- Within what context are returned entities managed?
- If renaming a `Product`, why is entity selection more suitable than a DTO?

### Exercise 2. Selecting SKUs only

Write a `CriteriaQuery<String>` returning SKUs of active products without loading `Product` entities only to call `getSku` afterward.

Compare transferred data and memory footprint against `CriteriaQuery<Product>` when only SKUs are needed.

### Exercise 3. Product card DTO

Define record:

~~~java
public record ProductCard(
    Long id, String sku, String name, BigDecimal price
) {}
~~~

Write a `CriteriaQuery<ProductCard>` using **`cb.construct`** with `WHERE active = true` and `ORDER BY name, id`. Why must constructor argument order match record components?

### Exercise 4. Constructor mismatch

Suppose a DTO expects:

~~~java
ProductCard(Long id, String sku, String name, BigDecimal price)
~~~

while the selection list passes:

~~~java
p.get("id"),
p.get("price"),
p.get("sku"),
p.get("name")
~~~

Analyze the resulting failure. If the DTO expects `Long id` while the database entity maps `id` as `UUID`, what must change in the constructor and Criteria result type?

### Exercise 5. Object[] and indices

Write a `CriteriaQuery<Object[]>` selecting `id`, `sku`, and `price`. Read each row via `row[0]`, `row[1]`, and `row[2]` with appropriate casts.

Then reorder SELECT to `sku`, `id`, `price` while leaving the reader code unchanged. Explain the `ClassCastException` hazard and why DTO/`Tuple` are easier to maintain.

### Exercise 6. Tuple with aliases

Write a `CriteriaQuery<Tuple>` selecting SKU, Name, and Price aliased as **sku**, **name**, and **price**. Read via:
1. `row.get("sku", String.class)`;
2. `row.get(1, String.class)`;
3. `row.getElements()` and `TupleElement`.

Questions: what happens on a nonexistent alias? Are two selections with the same alias permitted?

### Exercise 7. Building Tuple via cb.tuple

Rewrite Exercise 6 using:

~~~java
cq.select(cb.tuple(
    p.get("sku").alias("sku"),
    p.get("price").alias("price")
));
~~~

Distinguish its result type from `CriteriaQuery<Object[]>` using `cb.array` or `multiselect`.

### Exercise 8. Whole COUNT vs price COUNT

Using the dataset:
- What is `COUNT(Product)`?
- What is `COUNT(Product.price)`?
- Why do the two counts differ?

Write one `CriteriaQuery<Tuple>` retrieving both in one statement with aliases **allProducts** and **pricedProducts**, reading them as `Long.class`.

### Exercise 9. BigDecimal SUM and Integer SUM

Write:
- `CriteriaQuery<BigDecimal>` computing `SUM(price)`;
- `CriteriaQuery<Long>` computing `sumAsLong(stockQuantity)`.

Why should `SUM(price)` preserve `BigDecimal`? Why does `sumAsLong` help on `Integer` columns at scale?

### Exercise 10. AVG and NULLs

Suppose one product has a NULL price. Compare:
- `AVG(price)`;
- `AVG(COALESCE(price, 0))`.

Do they share the same denominator? When does treating NULL as 0 distort business meaning? If you need a scale-2 `BigDecimal` average, show how selecting `SUM` and non-null `COUNT` lets you divide under an explicit `RoundingMode`.

### Exercise 11. Grouping by Category

Write a `CriteriaQuery<Tuple>` selecting:
- `categoryId`;
- `categoryName`;
- `count(Product)`;
- `sum(price)`.

Use `LEFT JOIN Category` from `Product` and `GROUP BY categoryId/categoryName`. Across the sample data, what are the count and sum for Electronics, Furniture, and the uncategorized group?

### Exercise 12. INNER JOIN vs LEFT JOIN

Replace `LEFT JOIN` in Exercise 11 with `INNER JOIN`. Which group vanishes? Why are P05 and P06 excluded from the report?

Next, write a query starting from `Category` with `LEFT JOIN Products` to include empty categories with `count = 0`.

### Exercise 13. Conditional HAVING

Write a `CriteriaQuery<Tuple>` returning only categories with `COUNT(Product) >= 3`. Which group survives on the sample data?

Update the requirement to "Categories with at least two **active Products**". Explain why the active check belongs in `WHERE` before `GROUP BY`, whereas the count threshold belongs in `HAVING`.

### Exercise 14. Inflated COUNT from JOIN

A `Category` has three products. Querying from `Category` joined to `Products` with `count(category)` — will the result equal 1? Rewrite with `countDistinct(category.id)` to count unique `Category` identities.

Design a test illustrating the gap between joined row count and unique root count.

### Exercise 15. Child count of zero

A `Category` has zero products. Under `LEFT JOIN` from `Category` to `Product`:
- What can `count(category)` equal for the empty group?
- What is `count(product)`?
- When is `countDistinct(product.id)` appropriate?

Explain why picking the right expression inside `COUNT` is essential for meaningful output.

### Exercise 16. Wrongly collapsing groups by Name

Two distinct `Category` IDs share the name `"Accessories"`. A developer groups solely by `categoryName` and gets one row.

Rewrite using `GROUP BY categoryId, categoryName` to keep both entities separate. When would grouping by name alone actually be valid?

### Exercise 17. Grouped aggregate DTO constructor

Create `CategorySummary` with `categoryId`, `categoryName`, `productCount`, and `totalPrice`. Write a `CriteriaQuery<CategorySummary>` using `cb.construct`, `GROUP BY`, and `HAVING count >= 2`.

Compare with fetching `Tuple` and mapping manually in the service. For fixed-contract reports, which avoids type errors better?

### Exercise 18. Dataset with zero matching rows

Write two queries with `WHERE sku = "NO-RECORD"`:
1. Ungrouped `COUNT`;
2. `GROUP BY Category` with `COUNT`.

Predict `getSingleResult`/`getResultList` outputs. Add `SUM(price)` and contrast `0` vs `NULL`.

### Exercise 19. Choices for REST APIs

`GET /products` displays 50 cards with ID, Name, and Price. `PUT /products/{id}/name` updates a product name.

Choose between `Product` entity and `ProductCard` DTO for each endpoint, explaining:
- Dirty checking;
- Lazy associations;
- Sensitive fields;
- Why DTO is not a partial entity;
- Transaction boundaries.

### Exercise 20. Dynamic reporting with Tuple

A form allows choosing SKU/Name/Price/CategoryName. Define an enum `ReportColumn` and construct whitelisted aliased `Selection`s.

Explain why raw client-sent property strings must never be passed directly. If a user selects `CategoryName` twice, how do you prevent duplicate aliases?

### Exercise 21. CASE for stock status

Use `CASE` to project `stockState`:
- `UNKNOWN` if stock is NULL;
- `OUT_OF_STOCK` if stock = 0;
- `IN_STOCK` if stock > 0.

Add an `INVALID` branch if stock < 0. Include `stockState` alongside `SKU` in a `Tuple` and test all three or four cases.

### Exercise 22. Page query and total count query

Write a `CriteriaQuery<ProductCard>` returning 20 items for the current page and a `CriteriaQuery<Long>` counting matching items under the same `minPrice` + `deletedAt IS NULL` filters.

Why shouldn't `page.size()` serve as the total count? Can `dataQuery`'s `Root<Product>` be reused in `countQuery`? Write a `Predicate` helper reusing **logic** without reusing `Root` instances.

### Exercise 23. To-many joins corrupting SUM

A `Product` priced at 500,000 has 3 Tags and 4 Promotions. A query joins both Tags and Promotions and runs `SUM(price)`.

Why can the result be 6,000,000? Why is `SUM(DISTINCT price)` not a general fix? Propose computing at the `Product` grain prior to joining or using `EXISTS`.

### Exercise 24. Authorization and mandatory filters

A multi-tenant system has `Product.tenantId` and `deletedAt`. Write a `CriteriaQuery<ProductCard>` enforcing:
- server-authenticated `tenantId`;
- `deletedAt IS NULL`;
- optional client-supplied `minPrice`.

Why must the same security filters apply to the `CriteriaQuery<Long>` count query?

### Exercise 25. Picking the right dashboard approach

A dashboard needs product count, priced count, min price, max price, and total price. You could use:
- Five separate scalar queries;
- One `CriteriaQuery<Tuple>`;
- One `CriteriaQuery<ProductMetrics>` DTO constructor.

Compare performance goals, API contracts, and flexibility to change metrics. Implement your chosen option and explain why.

### Exercise 26. Writing integration tests to confirm results

Seed a fixture with two Categories, several Products, one Product with a NULL price, and one uncategorized Product. Test:
- `Product` entity selection;
- `ProductCard` DTO projection;
- `Tuple` with aliases;
- `COUNT(root)` vs `COUNT(price)`;
- `SUM(price)`;
- `LEFT JOIN` `groupBy`;
- `HAVING`;
- `COUNT DISTINCT` over a to-many join.

Insert `flush`/`clear` before querying so results read cleanly from a fresh persistence context, asserting exact fixture numbers.

## 26. Criteria selection reference table

| Goal | Result type | Basic selection |
|---|---|---|
| Return `Product` entity | `CriteriaQuery<Product>` | `cq.select(root)` |
| Return SKU | `CriteriaQuery<String>` | `cq.select(root.get("sku"))` |
| Return ID | `CriteriaQuery<Long>` | `cq.select(root.get("id"))` |
| Return Price | `CriteriaQuery<BigDecimal>` | `cq.select(root.get("price"))` |
| DTO card | `CriteriaQuery<ProductCard>` | `cb.construct(ProductCard.class, ...)` |
| Multiple columns by index | `CriteriaQuery<Object[]>` | `cq.multiselect(...)` |
| Multiple columns by alias | `CriteriaQuery<Tuple>` | `cq.multiselect(selection.alias(...))` |
| `Tuple` compound selection | `CriteriaQuery<Tuple>` | `cb.tuple(...)` |
| `Object[]` compound selection | `CriteriaQuery<Object[]>` | `cb.array(...)` |
| Count entities | `CriteriaQuery<Long>` | `cb.count(root)` |
| Count non-NULL field | `CriteriaQuery<Long>` | `cb.count(root.get("field"))` |
| Count distinct values | `CriteriaQuery<Long>` | `cb.countDistinct(path)` |
| Sum `BigDecimal` | `CriteriaQuery<BigDecimal>` | `cb.sum(root.<BigDecimal>get("price"))` |
| Sum `Integer` to `Long` | `CriteriaQuery<Long>` | `cb.sumAsLong(root.<Integer>get("stockQuantity"))` |
| Numeric average | `CriteriaQuery<Double>` | `cb.avg(numericExpression)` |
| Numeric Min/Max | `CriteriaQuery<NumberType>` | `cb.min(...)`, `cb.max(...)` |
| `Comparable` extrema | `CriteriaQuery<T>` | `cb.least(...)`, `cb.greatest(...)` |
| Multiple metrics in one row | `CriteriaQuery<Tuple>` | `multiselect(count, sum, min, max)` |
| Metrics DTO | `CriteriaQuery<ProductMetrics>` | `cb.construct(...aggregate expressions)` |
| One row per `Category` | `CriteriaQuery<Tuple>`/DTO | `groupBy(categoryId, categoryName)` |
| Filter groups by count | Same grouped query | `having(cb.gt(cb.count(root), n))` |
| Keep uncategorized products | Query with `LEFT JOIN` | `root.join("category", JoinType.LEFT)` |

The table illustrates building blocks, not full queries. Add `Root`/`FROM`, `WHERE`, and `orderBy` as needed, ensuring exact Java types per expression.

## 27. Checklist for choosing result types

Before implementing a Criteria query, answer in order:

1. **What should be returned?** Entity, DTO, scalar, `Tuple`, or `Object[]`?
2. **Must entities be mutated?** If dirty checking is needed, load managed entities inside an appropriate transaction.
3. **If read-only, are only needed columns selected?** DTOs/scalars avoid unnecessary entity graph hydration.
4. **Do `CriteriaQuery<T>` and `Selection<T>` match?** Never select `price` into a query typed for `Product`.
5. **Do DTO constructor parameters match order and types?** Watch `BigDecimal`, `Double`, `Long`, `Integer`, and `Instant`.
6. **Do `Tuple` selections have unique aliases?** Read using stable alias names.
7. **Is `Object[]` introducing magic indices?** Prefer DTO or `Tuple` for anything long-lived.
8. **Is an aggregate counting rows or nullable attributes?** `count(root)` differs from `count(nullableField)`.
9. **Do `SUM`/`AVG` skip NULLs?** Decide whether `COALESCE` fits business rules.
10. **How are empty datasets handled?** `COUNT = 0`, `SUM = NULL`; `GROUP BY` can return an empty list.
11. **Is a to-many `JOIN` involved?** `COUNT` and `SUM` can multiply across joined rows.
12. **Need `DISTINCT` or `GROUP BY`?** They serve different purposes.
13. **Is the report `Root` right?** Product-root preserves uncategorized groups; Category-root preserves empty categories.
14. **Is the `JOIN` type right?** `INNER` drops entities missing the association.
15. **Did you group by entity identity?** Avoid merging distinct entities that share a display name.
16. **Are `WHERE` and `HAVING` in the right places?** `WHERE` filters rows; `HAVING` filters groups.
17. **Can the query return multiple or zero groups?** Use `getResultList()` rather than `getSingleResult()` when empty/multi-group results are possible.
18. **Is pagination required?** Use deterministic ordering and bound result size.
19. **Is a matching count query needed?** Instantiate separate `Root` and `Predicate` nodes for count.
20. **Are mandatory security/soft-delete filters applied?** Never make them optional.
21. **Is N+1 possible?** Watch DTOs holding entities, lazy getters, or to-many joins.
22. **Have SQL plans, NULLs, collations, and dialects been verified?** Benchmark on the target DB when warranted.
23. **Does the read model define a clean contract?** Avoid exposing raw entities or `Tuple` in public APIs.
24. **Are edge cases tested?** Test NULLs, zero counts, join duplicates, and multiple categories sharing names.
25. **Do you understand report snapshot/transaction consistency?** Multi-query dashboards can observe concurrent writes at different points.

### 27.1. Quick decision flow

~~~text
Need to read data via JPA
         |
         +-- Need to mutate entities via domain logic?
         |       |
         |       +-- Yes → CriteriaQuery<Entity>, select(root)
         |                 use managed entities in a transaction
         |
         +-- Read-only?
                 |
                 +-- Single field?
                 |       → CriteriaQuery<String/Long/BigDecimal/...>
                 |
                 +-- Multiple fields, fixed schema?
                 |       → DTO + CriteriaBuilder.construct(...)
                 |
                 +-- Multiple fields, dynamic columns?
                 |       → Tuple + aliases + whitelist
                 |
                 +-- Very brief internal array?
                 |       → Object[] (watch positional order)
                 |
                 +-- One or more aggregate metrics?
                         |
                         +-- Single metric → scalar COUNT/SUM/AVG/...
                         |
                         +-- Fixed metrics → aggregate DTO
                         |
                         +-- Dynamic metrics → aggregate Tuple
                         |
                         +-- One row per group?
                                 → GROUP BY + HAVING if needed
                                   check join cardinality and NULLs
~~~

## 28. Summary

**Criteria API decouples data sources from result shapes.** Starting from `Root<Product>` never forces a query to return `Product`. Depending on purpose, you can choose:

- **Entity** via **`CriteriaQuery<Product>` and `select(root)`** to obtain JPA-managed objects;
- **DTO** via **`CriteriaBuilder.construct`** for read models with clear contracts;
- **Scalar** via `CriteriaQuery<String/Long/BigDecimal/Double>` for a single attribute or aggregate;
- **Tuple** via **`createTupleQuery`/`multiselect`/`alias`** for multi-column results and dynamic reports;
- **`Object[]`** for brief internal projections tolerant of positional indexing.

Functions such as **count, countDistinct, sum, sumAsLong, avg, min, max, least, and greatest** perform computations inside the database. **`GROUP BY`** partitions rows into groups, **`HAVING`** filters groups, and **`WHERE`** filters source rows prior to aggregation. Whenever NULLs or JOINs appear, know whether you are counting entities, counting non-null fields, or counting joined rows — otherwise reports fail silently while returning valid SQL.

**Core principle:** choose the return shape from business needs first, then align **`CriteriaQuery<T>` and `Selection`** types; keep constructors, aliases, and NULL semantics consistent, pick JOINs and aggregates at the right grain, enforce mandatory security filters, and verify against edge-case data. Doing so keeps queries **readable, structured, lean, and reliable**.
