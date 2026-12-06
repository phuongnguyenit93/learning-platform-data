# Distinguishing Managed Entity Mapping from Standalone Result Data

## 1. Why Can the Same SQL Statement Produce Two Different Kinds of Results?

In Jakarta Persistence (JPA), **Native SQL** lets you execute SQL written using database tables, columns, and dialect syntax. However, **writing the SQL is one thing; what kind of Java objects JPA interprets the SQL results as is another**.

Compare two calls:

```java
Query mappedQuery = em.createNativeQuery(
    "SELECT p.* FROM products p WHERE p.id = ?1",
    Product.class
);

Query rawQuery = em.createNativeQuery(
    "SELECT p.id, p.sku, p.name FROM products p WHERE p.id = ?1"
);
```

Both read from the `products` table, yet their results carry different semantics:

- With `Product.class`, JPA is instructed to **map each SQL row into a `Product` entity**. The returned entity belongs to the **persistence context** and can be *managed*.
- Without an entity mapping declaration, the second query typically returns **scalar values** or **`Object[]`** per row. Those are merely standalone data, not a `Product` tracked by JPA.

This distinction has major consequences in an application:

```text
                       SQL result set
                             |
               +-------------+--------------+
               |                            |
               v                            v
     Entity mapping declared?        Scalar / DTO projection?
               |                            |
               v                            v
         Managed entity                 Standalone data
         in persistence context         String / Number / Object[]
               |                        record / DTO
               v                            |
      dirty checking, identity map          v
      lifecycle, flush/refresh          No entity lifecycle
```

A `SELECT` query may return multiple columns, but **that does not mean JPA automatically treats it as an entity**. Conversely, a native SQL result mapped as an entity **is not a stateless DTO just because it came from hand-written SQL**.

This lesson explains how to choose between and distinguish the two result forms, how to use `createNativeQuery` and `@SqlResultSetMapping`, the implications for the persistence context, dirty checking, stale data, transactions, and how to design the data-reading layer.

## 2. Fundamentals: Managed Entities vs. Standalone Result Data

### 2.1. What Is a Managed Entity?

An entity is **managed** when **that exact Java instance** is tracked by an `EntityManager`'s persistence context.

```java
Product product = em.find(Product.class, 10L);

if (product != null) {
    System.out.println(em.contains(product)); // true
}
```

When an entity is managed, the JPA provider is generally responsible for:

- Maintaining an **identity map**: the same entity identity within the same context resolves to the same managed instance.
- Tracking state changes (*dirty checking*) according to the provider's mechanism.
- Synchronizing valid changes to the database upon `flush` or commit within an active transaction.
- Supporting lifecycle operations such as `refresh`, `detach`, and `remove`.
- Applying optimistic locking when the mapping includes `@Version` and the operation requires it.

Being managed does **not** mean the database was queried on the latest access, nor does it mean the data is committed.

### 2.2. What Is Standalone Result Data?

Standalone results can take forms such as:

```java
String sku = "KB-001";
Long count = 12L;
Object[] row = {10L, "KB-001", "Keyboard"};
ProductSummary summary = new ProductSummary(
    "KB-001", "Keyboard", new BigDecimal("890000.00")
);
```

In these four examples, the values are **not managed `Product` entities**. They may originate from an SQL query, yet JPA does not register them in the identity map, does not dirty-check them, and does not write DTO modifications back to the table.

A `record` or DTO holding `id`, `sku`, and `name` **is still a DTO**. Having field names identical to an entity does not make it an entity.

### 2.3. Comparison Table

| Criterion | Mapped and Managed Entity | Standalone Scalar/DTO |
|---|---|---|
| Examples | `Product` from a native query with `Product.class` | `String`, `Number`, `Object[]`, `ProductSummary` |
| Present in persistence context? | Yes, when the query runs validly within that context | No, unless the result structure separately contains a managed entity |
| `em.contains(value)` | Can return `true` for a managed entity | Not applicable to DTO/scalar; do not use for checking |
| Dirty checking | Yes, for managed fields | No |
| Modifying fields then committing | Can emit an UPDATE inside a valid transaction | Does not emit an UPDATE automatically |
| Identity map | Same key/entity in context receives the same instance | Each query may instantiate new objects; no identity guarantee |
| `refresh` | Works on valid managed entities | Not usable on DTO/scalar |
| Best suited for | Domain/lifecycle operations on entities | Reports, dashboards, data exports, API read models |
| Mapping coupling | Requires enough columns to reconstruct the mapped entity | Needs only the output columns/expressions |

**Key takeaway:** It is how JPA **maps the result set** that governs the lifecycle of the result, not whether the SQL starts with `SELECT` or returns column names matching an entity.

## 3. Sample Entity and Schema Used in This Lesson

### 3.1. `Product` Entity

```java
package com.example.catalog.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "product_name", nullable = false, length = 160)
    private String name;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    protected Product() {
    }

    public Product(String sku, String name, BigDecimal unitPrice) {
        this.sku = Objects.requireNonNull(sku);
        rename(name);
        changePrice(unitPrice);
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

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public long getVersion() {
        return version;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.name = newName;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.unitPrice = newPrice;
    }
}
```

The entity includes:

- Primary key `id`.
- Properties mapped to SQL column names.
- `@Version` for JPA optimistic locking.
- A no-argument constructor for JPA.
- Two domain operations: `rename` and `changePrice`.

### 3.2. Illustrative PostgreSQL Schema

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    product_name VARCHAR(160) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    row_version BIGINT NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE INDEX ix_order_lines_product_id
    ON order_lines(product_id);
```

The `order_lines` table supports examples reporting how many times a product appears in orders. In this lesson, there is no need to declare an `OrderLine` entity to execute native SQL reading directly from `order_lines`.

Sample data:

| ID | SKU | product_name | unit_price | row_version |
|---:|---|---|---:|---:|
| 10 | KB-001 | Mechanical Keyboard | 890000.00 | 2 |
| 11 | MS-002 | Wireless Mouse | 390000.00 | 0 |
| 12 | USB-003 | USB 64GB | 160000.00 | 4 |

Because `unitPrice` is a `BigDecimal`, monetary comparisons in Java should use `compareTo` or consistent scale normalization rules, rather than assuming `BigDecimal.equals` returns true across different scales.

## 4. Where Does Native SQL Differ from JPQL?

### 4.1. JPQL Query

```jpql
SELECT p
FROM Product p
WHERE p.id = :id
```

This queries the **`Product` entity**, written in terms of entity names and Java properties. The provider normally returns a managed entity.

### 4.2. Entity-Mapped Native SQL Query

```java
Query query = em.createNativeQuery(
    "SELECT p.* FROM products p WHERE p.id = ?1",
    Product.class
);
```

The SQL uses **table name `products`** and column **`id`**. The `Product.class` argument asks JPA to map the result into `Product`.

### 4.3. Column-Only Native SQL Query

```java
Query query = em.createNativeQuery(
    "SELECT p.sku, p.product_name " +
    "FROM products p WHERE p.id = ?1"
);
```

There is no entity result mapping; the columns are returned as standalone values. They are **not automatically assembled into a managed `Product`**.

### 4.4. Using `Query`

Standard JPA API:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.Query;

Query nativeQuery = em.createNativeQuery(
    "SELECT p.* FROM products p WHERE p.id = ?1",
    Product.class
);

nativeQuery.setParameter(1, 10L);

Product product = (Product) nativeQuery.getSingleResult();
```

Note that `createNativeQuery(...)` overloads return `Query`, so cast the result according to the mapping. Do not assume all native query methods return `TypedQuery<Product>` like `em.createQuery(jpql, Product.class)`.

## 5. Approach 1: `createNativeQuery(sql, Product.class)` Returns a Managed Entity

### 5.1. Example Loading Product

```java
Query query = em.createNativeQuery(
    "SELECT p.* FROM products p WHERE p.id = :id",
    Product.class
);

query.setParameter("id", 10L);

Product product = (Product) query.getSingleResult();

System.out.println(product.getSku());       // KB-001
System.out.println(product.getUnitPrice()); // 890000.00
System.out.println(em.contains(product));   // true
```

This example uses a named parameter in a native query, a capability often supported by providers. **To ensure portability under JPA for native SQL, prefer positional parameters** if you want to avoid relying on how a provider handles named native parameters:

```java
Query query = em.createNativeQuery(
    "SELECT p.* FROM products p WHERE p.id = ?1",
    Product.class
);
query.setParameter(1, 10L);
```

When no record is found, `getSingleResult()` can throw `NoResultException`; if the query unexpectedly returns multiple rows, it can throw `NonUniqueResultException`. For a single primary key, the result is normally 0 or 1 row when data is valid.

### 5.2. Why Is the Returned Entity Managed?

Because the query explicitly requested mapping to **an entity type known to JPA**. The provider applies `Product` metadata:

- `@Entity`/`@Table` identifies the type and table.
- `@Id` identifies persistent identity.
- `@Column` maps fields to columns.
- `@Version` identifies the version field for optimistic locking.
- Associations, inheritance, and converters also belong to the entity mapping.

The result is integrated into the current persistence context. If `Product` ID 10 is already present in that context, the provider must maintain entity identity consistency rather than creating a second managed object for the same persistent identity.

### 5.3. Native Entities Still Receive Dirty Checking

Suppose a valid `RESOURCE_LOCAL` transaction is active:

```java
em.getTransaction().begin();

try {
    Product product = (Product) em.createNativeQuery(
            "SELECT p.* FROM products p WHERE p.id = ?1",
            Product.class
        )
        .setParameter(1, 10L)
        .getSingleResult();

    product.rename("Mechanical Keyboard New Edition");

    // No need for em.merge(product) because product is already managed.
    em.flush();

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
```

Modifying `product` can generate an SQL `UPDATE` through dirty checking on flush/commit.

**This is the crucial difference from a DTO:** a `Product` returned via native entity mapping has the same JPA lifecycle as an entity loaded via `find` or a JPQL entity query. It is not a “read-only snapshot” simply because native SQL was used.

### 5.4. Do Not Persist or Merge a Managed Entity Again

```java
Product product = (Product) em.createNativeQuery(
        "SELECT p.* FROM products p WHERE p.id = ?1",
        Product.class
    )
    .setParameter(1, 10L)
    .getSingleResult();

if (em.contains(product)) {
    product.changePrice(new BigDecimal("950000.00"));
}
```

Do not call `em.persist(product)` thinking you need to “save the instance loaded from SQL”; the entity is already managed. `em.merge(product)` is also unnecessary merely to update properties of a managed entity.

To perform a business update, load the managed entity inside a transaction and invoke the appropriate domain method along with validation and authorization.

## 6. Identity Map: The Same ID Can Be the Exact Same Java Object

### 6.1. Comparing `find` and a Native Entity Query

```java
Product byFind = em.find(Product.class, 10L);

Product byNative = (Product) em.createNativeQuery(
        "SELECT p.* FROM products p WHERE p.id = ?1",
        Product.class
    )
    .setParameter(1, 10L)
    .getSingleResult();

System.out.println(byFind == byNative);         // true
System.out.println(em.contains(byNative));      // true
```

Within the same persistence context, both loading paths for the same persistent identity resolve to the **same managed instance**. They are not two independent copies for comparing database state.

### 6.2. Why Might a Fresh Native SELECT Still Return the Old Field Value?

Suppose:

```java
Product product = em.find(Product.class, 10L);

product.rename("New in-memory name");

Product again = (Product) em.createNativeQuery(
        "SELECT p.* FROM products p WHERE p.id = ?1",
        Product.class
    )
    .setParameter(1, 10L)
    .getSingleResult();

System.out.println(product == again); // true
System.out.println(again.getName());  // May still be the name in the context.
```

Even though the SQL runs to locate the row, **native entity mapping should not be relied upon to automatically refresh every property** of an already-managed entity. The provider must preserve the identity map and may avoid overwriting in-memory values with values from the result set.

Running the query might also trigger a flush beforehand, depending on flush mode, provider, and synchronization conditions. Thus, observing the new name after the query does not prove an independent SELECT just verified committed database state.

### 6.3. What to Do When You Need the Latest Database Values

If `product` is managed, you can consider:

```java
em.flush();             // Synchronize pending changes first if needed.
em.refresh(product);    // Reload DB state into the managed entity.
```

Or after a successful transaction commit:

1. Close or end the context managing the entity.
2. Open a new `EntityManager` and read transaction.
3. Re-query with an appropriate cache policy.
4. If you need to inspect the source table directly, read scalar SQL/JDBC.

**`refresh` only reflects data visible to the current transaction**; it does not prove commit. `clear` or `detach` removes entities from L1, but can discard pending unflushed changes; shared L2 cache must also be considered.

## 7. When Mapping Entities, SELECT Sufficient Columns

### 7.1. Do Not Mistake a Partial Column Projection for a Full Entity

The SQL:

```sql
SELECT id, sku
FROM products
WHERE id = 10;
```

may be valid SQL, yet:

```java
em.createNativeQuery(
    "SELECT id, sku FROM products WHERE id = ?1",
    Product.class
);
```

is **not a portable way to ask JPA to materialize a managed `Product`** when the entity also maps `name`, `unitPrice`, and `version`.

When mapping an entity, the provider needs the columns required by the entity's metadata. Missing columns can cause exceptions, incomplete objects, or provider-dependent behavior. `@Version` fields, inheritance discriminators, foreign keys, and required mapping columns make partial entity projections even less reliable.

### 7.2. Clear Choices

If you need a managed entity:

```sql
SELECT p.*
FROM products p
WHERE p.id = ?
```

If you only need two columns:

```sql
SELECT p.id, p.sku
FROM products p
WHERE p.id = ?
```

and map the result into a DTO or scalars.

### 7.3. Pros and Cons of `SELECT *`

`SELECT p.*` is convenient when querying a single table whose structure matches the entity, but note:

- Joining multiple tables with `SELECT *` can produce **duplicate column names** (`id`, `name`), creating ambiguity during ORM mapping.
- Select only the **columns of the entity being mapped**, e.g., `p.*` rather than `*` across multiple tables.
- Schema migrations can add new columns; JPA metadata also needs consistent management.
- With multi-entity native queries, specific aliases or `@FieldResult` entries may be necessary.
- For reports needing only a few columns, `SELECT *` transfers unnecessary data and obscures the output contract.

There is no rule requiring every native entity query to use `*`. What is required is that **the result set contains the columns and aliases expected by the entity mapping**.

## 8. Approach 2: Native SQL Without Entity Mapping Returns Raw Data

### 8.1. Single Scalar Column

```java
Object raw = em.createNativeQuery(
        "SELECT p.product_name FROM products p WHERE p.id = ?1"
    )
    .setParameter(1, 10L)
    .getSingleResult();

String name = (String) raw;
```

The query returns a single `product_name` column, so the result value is typically a `String`. It is **not a `Product`**. Reassigning the `name` variable does not cause JPA to update the `products` table.

### 8.2. Multiple Columns: `Object[]`

```java
Object raw = em.createNativeQuery(
        "SELECT p.id, p.sku, p.unit_price " +
        "FROM products p WHERE p.id = ?1"
    )
    .setParameter(1, 10L)
    .getSingleResult();

Object[] row = (Object[]) raw;

Number idNumber = (Number) row[0];
Long id = idNumber.longValue();

String sku = (String) row[1];
BigDecimal price = (BigDecimal) row[2];
```

Meaning:

- `row[0]` corresponds to `p.id`.
- `row[1]` corresponds to `p.sku`.
- `row[2]` corresponds to `p.unit_price`.
- Ordering follows the **column order in SELECT**, not field names on `Product`.

For raw native queries, specific numeric types can vary by JDBC driver/provider and SQL expression. For instance, a `BIGINT` key may come back as `Long`, but to handle varying numeric types safely, consider reading through `Number` instead of assuming everything casts directly to `Long`.

### 8.3. Multi-Row Query

```java
@SuppressWarnings("unchecked")
List<Object[]> rows = em.createNativeQuery(
        "SELECT p.id, p.sku, p.product_name " +
        "FROM products p " +
        "WHERE p.unit_price >= ?1 " +
        "ORDER BY p.id"
    )
    .setParameter(1, new BigDecimal("300000.00"))
    .getResultList();

for (Object[] row : rows) {
    long id = ((Number) row[0]).longValue();
    String sku = (String) row[1];
    String name = (String) row[2];

    System.out.printf("%d - %s - %s%n", id, sku, name);
}
```

Using `Object[]` is quick for prototyping or simple internal handling, but error-prone regarding positions and types when the query changes.

### 8.4. Single Column and Multiple Columns Have Different Shapes

Do not assume every native result row is an `Object[]`:

```java
Object oneColumn =
    em.createNativeQuery("SELECT COUNT(*) FROM products")
      .getSingleResult();

Object manyColumns =
    em.createNativeQuery(
        "SELECT id, sku FROM products WHERE id = ?1"
    )
    .setParameter(1, 10L)
    .getSingleResult();
```

One column typically yields a scalar, whereas multiple columns typically yield an `Object[]`. With explicit result-set mappings or provider extensions, the shape depends on the configured mapping.

### 8.5. `COUNT(*)` and Numeric Types

```java
Object rawCount = em.createNativeQuery(
    "SELECT COUNT(*) FROM products"
).getSingleResult();

long count = ((Number) rawCount).longValue();
```

Some environments return `Long`, while others return a different `Number` subtype. Do not hard-cast to `Integer` assuming all drivers map identically.

If a report needs very large precision or `DECIMAL` aggregates, choose an appropriate type and consider `@ColumnResult(type=...)` when using an explicit mapping.

## 9. Why Does Raw Data Not Receive Dirty Checking?

### 9.1. `Object[]` Only Holds Values

```java
Object[] row = (Object[]) em.createNativeQuery(
        "SELECT p.id, p.product_name " +
        "FROM products p WHERE p.id = ?1"
    )
    .setParameter(1, 10L)
    .getSingleResult();

row[1] = "New name inside Object[]";
```

This simply replaces an element in a Java array. No mapped `Product` entity is modified, so `flush`/commit **will not emit an UPDATE** from this change.

### 9.2. DTOs Are No Different

```java
public record ProductSummary(
    Long id,
    String sku,
    String name,
    BigDecimal unitPrice
) {}
```

`ProductSummary` is a data carrier. Even if the DTO contains the same fields and ID as `Product`, JPA **does not manage it as an entity**.

To update a `Product` from DTO data, the service should load the managed `Product` by ID and apply controlled changes:

```java
Product managed = em.find(Product.class, summary.id());

if (managed == null) {
    throw new IllegalArgumentException("Product does not exist");
}

managed.rename(summary.name());
```

This must run inside an appropriate transaction, with proper authorization and validation checks. Do not attempt `em.merge(summary)`: `merge` expects an entity, not an arbitrary DTO.

### 9.3. DTOs Are Ideal for Read Models

For read-only queries serving:

- Product lists for a frontend.
- Total revenue reports.
- Aggregate dashboards.
- CSV/JSON exports.
- Queries using window functions, CTEs, or computed columns.
- Combined data across multiple tables that does not match a single entity.

standalone data is usually **a better fit** than forcing the output into a managed entity.

## 10. Converting `Object[]` to a DTO in the Java Layer

### 10.1. Read Model Record

```java
package com.example.catalog.readmodel;

import java.math.BigDecimal;

public record ProductSummary(
    Long id,
    String sku,
    String name,
    BigDecimal unitPrice
) {}
```

### 10.2. Manual Conversion

```java
List<ProductSummary> results = new ArrayList<>();

@SuppressWarnings("unchecked")
List<Object[]> rows = em.createNativeQuery(
        "SELECT id, sku, product_name, unit_price " +
        "FROM products " +
        "WHERE unit_price BETWEEN ?1 AND ?2 " +
        "ORDER BY id"
    )
    .setParameter(1, new BigDecimal("100000.00"))
    .setParameter(2, new BigDecimal("900000.00"))
    .getResultList();

for (Object[] row : rows) {
    ProductSummary summary = new ProductSummary(
        ((Number) row[0]).longValue(),
        (String) row[1],
        (String) row[2],
        (BigDecimal) row[3]
    );

    results.add(summary);
}
```

Requires importing `java.util.List` and `java.util.ArrayList`. This is explicit, though brittle if SELECT columns are reordered without updating array indices.

### 10.3. Pros and Cons

Pros:

- No dependency on the entire entity mapping.
- Reads only the columns needed.
- DTO is tailored for the response and immune to dirty checking.
- No risk of accidental JPA writes when modifying the DTO.

Cons:

- Positional mapping via `row[n]` is hard to maintain.
- Requires handling JDBC numeric/date/null types.
- Incorrect casts cause runtime errors.
- Mapping code is easily duplicated across call sites.

As the number of queries grows, consider `@SqlResultSetMapping` with `@ConstructorResult` or a well-structured mapper.

## 11. `@SqlResultSetMapping`: Declaring How Native SQL Results Are Interpreted

### 11.1. Why Result-Set Mapping Is Needed

A native query can return:

- An entity.
- A set of scalar columns.
- A DTO.
- A combination of an entity and computed columns.

JPA lets you declare **`@SqlResultSetMapping`** to describe how SQL columns are mapped to Java objects.

Main elements:

| Component | Purpose |
|---|---|
| `@EntityResult` | Maps SQL columns into a JPA entity |
| `@FieldResult` | Binds an entity property name to a specific column alias |
| `@ColumnResult` | Maps a scalar column or expression |
| `@ConstructorResult` | Invokes a DTO class constructor from a set of columns |
| `@SqlResultSetMapping` | Names a result-set mapping configuration |

Mappings are typically declared on an entity class or a class scanned by JPA as persistence unit metadata. The examples below assume the annotations are **placed on `Product`**.

### 11.2. Naming and Using a Mapping

```java
@SqlResultSetMapping(
    name = "ProductNameColumns",
    columns = {
        @ColumnResult(name = "sku", type = String.class),
        @ColumnResult(name = "product_name", type = String.class)
    }
)
@Entity
@Table(name = "products")
public class Product {
    // ... fields/methods as shown previously ...
}
```

Invocation:

```java
Query query = em.createNativeQuery(
    "SELECT sku, product_name FROM products WHERE id = ?1",
    "ProductNameColumns"
);

query.setParameter(1, 10L);

Object[] columns = (Object[]) query.getSingleResult();

String sku = (String) columns[0];
String name = (String) columns[1];
```

The `ProductNameColumns` mapping declares only **two ColumnResult entries**. Even though the annotation sits on `Product`, the result **does not become a managed `Product`**: it remains two scalar values.

**Placing a mapping annotation on an entity does not mean that mapping returns entities.** Inspect whether the mapping defines `entities`, `columns`, or `classes`.

## 12. `@EntityResult`: Mapping Using Entity Metadata

### 12.1. When SQL Uses Standard Column Names

If the native query returns columns matching `Product`'s metadata, you can write:

```java
@SqlResultSetMapping(
    name = "MappedProduct",
    entities = @EntityResult(entityClass = Product.class)
)
```

Execution:

```java
Product product = (Product) em.createNativeQuery(
        "SELECT p.* FROM products p WHERE p.id = ?1",
        "MappedProduct"
    )
    .setParameter(1, 10L)
    .getSingleResult();

System.out.println(em.contains(product)); // true
```

The mapping declares an `EntityResult`, so the entity enters the persistence context just as with `createNativeQuery(sql, Product.class)`.

### 12.2. When SQL Aliases Differ from Mapped Column Names

Suppose a SQL query renames the aliases:

```sql
SELECT
    p.id AS pid,
    p.sku AS psku,
    p.product_name AS pname,
    p.unit_price AS price_value,
    p.row_version AS version_value
FROM products p
WHERE p.id = ?;
```

You must map each alias to the corresponding entity property:

```java
@SqlResultSetMapping(
    name = "AliasedProductEntity",
    entities = @EntityResult(
        entityClass = Product.class,
        fields = {
            @FieldResult(name = "id", column = "pid"),
            @FieldResult(name = "sku", column = "psku"),
            @FieldResult(name = "name", column = "pname"),
            @FieldResult(name = "unitPrice", column = "price_value"),
            @FieldResult(name = "version", column = "version_value")
        }
    )
)
```

`@FieldResult.name` uses the **Java property name**, whereas `@FieldResult.column` uses the **alias in the SQL result set**.

Running it:

```java
Product product = (Product) em.createNativeQuery(
        "SELECT p.id AS pid, p.sku AS psku, " +
        "p.product_name AS pname, " +
        "p.unit_price AS price_value, " +
        "p.row_version AS version_value " +
        "FROM products p WHERE p.id = ?1",
        "AliasedProductEntity"
    )
    .setParameter(1, 10L)
    .getSingleResult();
```

**Do not think of `FieldResult` as defining new getters.** It merely maps already-configured entity fields to SQL column aliases.

### 12.3. EntityResult Still Produces Managed Entities

Even when `FieldResult` uses custom aliases, the result is still a `Product` inside the persistence context, with dirty checking, optimistic locking, and identity map semantics. Do not use `EntityResult` just to “map columns conveniently” when you actually want a standalone read-only DTO.

### 12.4. Multiple Result Mappings

An entity can declare multiple named mappings via the `@SqlResultSetMappings` container:

```java
@SqlResultSetMappings({
    @SqlResultSetMapping(
        name = "MappedProduct",
        entities = @EntityResult(entityClass = Product.class)
    ),
    @SqlResultSetMapping(
        name = "ProductNameColumns",
        columns = {
            @ColumnResult(name = "sku", type = String.class),
            @ColumnResult(name = "product_name", type = String.class)
        }
    )
})
@Entity
public class Product {
    // ...
}
```

This shows how multiple mappings are organized; do not declare `@Entity` twice on `Product` if you are adding annotations to the existing `Product` class from earlier.

## 13. `@ConstructorResult`: Creating Standalone DTOs

### 13.1. DTO for a Sales-Line Count Report

Suppose we want to return SKU and the **count of `OrderLine` rows** referencing each product.

```java
package com.example.catalog.readmodel;

public record ProductSalesSummary(
    String sku,
    Long orderLineCount
) {}
```

The DTO is not annotated with `@Entity`.

### 13.2. Declaring the Mapping

On an entity recognized by JPA, declare:

```java
@SqlResultSetMapping(
    name = "ProductSalesSummaryMapping",
    classes = @ConstructorResult(
        targetClass = ProductSalesSummary.class,
        columns = {
            @ColumnResult(name = "sku", type = String.class),
            @ColumnResult(name = "order_line_count", type = Long.class)
        }
    )
)
```

The order of `@ColumnResult` entries **must match the record's constructor parameter order**:

```java
ProductSalesSummary(String sku, Long orderLineCount)
```

Alias names must match the SELECT columns returned, rather than being inferred from Java member names.

### 13.3. Corresponding Native Query

```java
@SuppressWarnings("unchecked")
List<ProductSalesSummary> reports = em.createNativeQuery(
        "SELECT p.sku AS sku, " +
        "COUNT(ol.id) AS order_line_count " +
        "FROM products p " +
        "LEFT JOIN order_lines ol ON ol.product_id = p.id " +
        "GROUP BY p.id, p.sku " +
        "ORDER BY p.sku",
        "ProductSalesSummaryMapping"
    )
    .getResultList();

for (ProductSalesSummary report : reports) {
    System.out.printf(
        "%s: %d lines%n",
        report.sku(),
        report.orderLineCount()
    );
}
```

Each row is a standalone `ProductSalesSummary`. No managed `Product` is instantiated just because the SQL queries the `products` table.

### 13.4. Why Use COUNT Instead of SUM in the Simple Example?

`COUNT(ol.id)` counts order-line rows, and `Long` is a commonly suitable type for `@ColumnResult(type=Long.class)`.

If the business requirement wants **total units sold**, use `SUM(ol.quantity)`, keeping in mind the returned numeric type, null values when a product has no `OrderLine`, and appropriate `COALESCE` handling. Order-line count and total quantity are **two distinct quantities**.

### 13.5. ConstructorResult Has No Dirty Checking

```java
ProductSalesSummary report = reports.get(0);
```

This is an immutable record instantiated by its constructor. It has no setters, and even with a mutable DTO, JPA does not track DTO mutations.

When `@ConstructorResult.targetClass` points to **an entity class** rather than a DTO, the JPA specification defines specific state rules (new or detached depending on whether identifier fields are populated in the constructor result). Do not treat constructor mapping of an entity as a safe substitute for `@EntityResult` to get managed entities. **For read models, using a non-entity class or record is clearer.**

## 14. `@ColumnResult`: When Only Explicitly Typed/Named Scalars Are Needed

### 14.1. Single Scalar

```java
@SqlResultSetMapping(
    name = "ProductCountScalar",
    columns = @ColumnResult(
        name = "product_count",
        type = Long.class
    )
)
```

Query:

```java
Number countValue = (Number) em.createNativeQuery(
        "SELECT COUNT(*) AS product_count FROM products",
        "ProductCountScalar"
    )
    .getSingleResult();

long count = countValue.longValue();
```

A single `ColumnResult` normally produces a scalar value with no entity lifecycle.

### 14.2. Multiple Scalars

```java
@SqlResultSetMapping(
    name = "ProductIdAndSku",
    columns = {
        @ColumnResult(name = "id_value", type = Long.class),
        @ColumnResult(name = "sku_value", type = String.class)
    }
)
```

```java
Object[] values = (Object[]) em.createNativeQuery(
        "SELECT id AS id_value, sku AS sku_value " +
        "FROM products WHERE id = ?1",
        "ProductIdAndSku"
    )
    .setParameter(1, 10L)
    .getSingleResult();
```

Using `@SqlResultSetMapping` does not automatically cause JPA to create entities; **`ColumnResult` only carries the value of an SQL column or expression**.

### 14.3. SQL Aggregates and Output Types

When using expressions like `COUNT(*)`, `AVG(...)`, `SUM(...)`, `ROW_NUMBER()`, or `CAST(...)`, the type returned by the database/driver can differ from the underlying entity attribute type.

`@ColumnResult(type=...)` specifies the desired Java type via JPA's mapping mechanism, but it must be a type **compatible with the SQL value and the provider's conversion support**. You cannot force an arbitrary string into a `Long` with an annotation alone when no valid conversion rule exists.

## 15. Combining Managed Entities and Scalars in the Same Row

### 15.1. Practical Requirement

A screen might need:

- The `Product` entity for domain operations.
- The related `OrderLine` count for display.

Instead of two separate queries, you can use a combined mapping:

```java
@SqlResultSetMapping(
    name = "ProductAndOrderLineCount",
    entities = @EntityResult(entityClass = Product.class),
    columns = @ColumnResult(
        name = "line_count",
        type = Long.class
    )
)
```

### 15.2. SQL and Results

```java
@SuppressWarnings("unchecked")
List<Object[]> rows = em.createNativeQuery(
        "SELECT p.*, (" +
        "    SELECT COUNT(*) FROM order_lines ol " +
        "    WHERE ol.product_id = p.id" +
        ") AS line_count " +
        "FROM products p ORDER BY p.id",
        "ProductAndOrderLineCount"
    )
    .getResultList();

for (Object[] row : rows) {
    Product product = (Product) row[0];
    Long lineCount = (Long) row[1];

    System.out.println(em.contains(product)); // true
    System.out.println(product.getSku() + ": " + lineCount);
}
```

This is a **mixed** result shape:

```text
Object[] row
   |
   +--- [0] Product              ---> managed entity
   |
   +--- [1] Long lineCount       ---> standalone scalar
```

It is incorrect to say **the entire `Object[]` is managed**, and equally incorrect to say **the `Product` inside `Object[]` is not managed**. Each component follows the semantics of `@EntityResult` or `@ColumnResult`.

### 15.3. When Should It Be Split into a Pure DTO Instead?

If the screen only reads `sku`, `name`, and `lineCount`, returning a managed `Product` may be unnecessary. A `ProductWithCount` record populated via `ConstructorResult` is simpler:

- Loads only the columns needed for display.
- Avoids inflating the number of managed entities in the context.
- Prevents accidental entity edits in the presentation layer.
- Produces an output contract that serializes easily to JSON.

Conversely, if the service continues executing logic that mutates `Product` **within the same transaction**, having a managed entity can be appropriate. Choose by purpose, not mapping habit.

## 16. Joining Multiple Entities in Native SQL and Duplicate Aliases

### 16.1. Common Mistake with `SELECT *`

Suppose two tables both have `id` and `name`:

```sql
SELECT *
FROM products p
JOIN categories c ON c.id = p.category_id;
```

The result set will contain two `id` columns, two `name` columns, and indistinguishable aliases. If asked to map entities from this native query, the provider may fail on duplicate aliases or pick up the wrong metadata.

Better approach:

```sql
SELECT p.*
FROM products p
JOIN categories c ON c.id = p.category_id
WHERE c.enabled = TRUE;
```

If you only want to return **`Product`**, you can still use the JOIN for **filtering** while selecting only `p.*` columns to map `Product`.

### 16.2. Two Entities in the Same Result Row

When you genuinely need both `Product` and `Category`, you can define a result-set mapping with **two `EntityResult` entries**, using distinct aliases / `@FieldResult` mappings for each entity's columns.

Each row then typically becomes an `Object[]` containing two managed entities, though the row count follows the JOIN multiplicity. All identifier columns and essential fields for both entities must be mapped properly, especially when associations, versions, or inheritance are involved.

Because multi-entity mappings quickly become complex and sensitive to schema/provider details, a combined DTO is usually easier to maintain when serving a read model.

### 16.3. 1-to-N JOINs Can Duplicate Entities in the Result List

```sql
SELECT p.*
FROM products p
JOIN order_lines ol ON ol.product_id = p.id;
```

If `Product` ID 10 appears in three `OrderLine` rows, the SQL result set contains three rows for that product. When mapped with `Product.class`, the persistence context holds **the same managed `Product` instance for ID 10**, yet the returned list can contain repeated references corresponding to the SQL rows.

Do not assume `List<Product>` automatically deduplicates by ID. If you need unique `Product` entries, use SQL `DISTINCT` or rewrite with `EXISTS`:

```sql
SELECT p.*
FROM products p
WHERE EXISTS (
    SELECT 1
    FROM order_lines ol
    WHERE ol.product_id = p.id
);
```

**The identity map ensures a single managed instance per identity, not logical deduplication of query rows.**

## 17. Native SQL on Objects Already Present in the Persistence Context

### 17.1. A Managed Entity Can Hold Stale State

Suppose:

```java
Product product = em.find(Product.class, 10L);
String before = product.getName();
```

Then another SQL statement updates the row directly (from another application, a trigger, or a native UPDATE). `product` remains a managed instance, but the provider **is not guaranteed to know** about changes made outside ORM dirty checking.

When executing a native entity SELECT:

```java
Product again = (Product) em.createNativeQuery(
        "SELECT p.* FROM products p WHERE p.id = ?1",
        Product.class
    )
    .setParameter(1, 10L)
    .getSingleResult();
```

`again` may still be `product`. A native entity query is not guaranteed to reload a fresh snapshot because the context must protect entity identity and already-managed state.

### 17.2. Native Scalar SELECT Is Separate from Entity State

If you want to inspect the column value visible to the current transaction:

```java
String dbName = (String) em.createNativeQuery(
        "SELECT product_name FROM products WHERE id = ?1"
    )
    .setParameter(1, 10L)
    .getSingleResult();

System.out.println("Managed: " + product.getName());
System.out.println("SQL scalar: " + dbName);
```

A scalar query does not map to a managed `Product`, so it shows what the database returns at query time under the current **transaction, isolation level, and data source**.

However:

- It does not prove a transaction has committed.
- If pending changes exist, the provider may flush before running the query depending on flush mode and mechanisms.
- If the transaction holds an older snapshot, the SQL query can also observe older state relative to another transaction.
- If reading from a replica, replication lag may occur.

**Standalone data bypasses the entity identity map, but it does not bypass database consistency rules.**

### 17.3. `refresh` and `clear` Serve Distinct Roles

```java
em.flush();
em.refresh(product);
```

`refresh` reloads the state of a **managed `Product`** from the database. By contrast:

```java
em.flush();
em.clear();
Product reloaded = em.find(Product.class, 10L);
```

`clear` detaches all entities from the L1 cache before reloading. Calling `clear` before `flush` discards pending changes.

With L2/shared caches, `clear` is not always enough to force a direct table SELECT. When physical verification is required, use a native scalar/JDBC query after commit against the source database or apply an appropriate cache bypass.

## 18. Native UPDATE/DELETE Does Not Behave Like Dirty Checking

### 18.1. Native UPDATE Modifies the Database Directly

```java
em.getTransaction().begin();

int changed = em.createNativeQuery(
        "UPDATE products " +
        "SET product_name = ?1 " +
        "WHERE id = ?2"
    )
    .setParameter(1, "Name updated by SQL")
    .setParameter(2, 10L)
    .executeUpdate();

em.getTransaction().commit();
```

`executeUpdate()` executes DML and typically returns the affected row count according to driver/provider semantics. It **does not instantiate a new managed `Product`**.

### 18.2. Stale Context After UPDATE

```java
Product managed = em.find(Product.class, 10L);

em.createNativeQuery(
        "UPDATE products SET product_name = ?1 WHERE id = ?2"
    )
    .setParameter(1, "SQL Updated Name")
    .setParameter(2, 10L)
    .executeUpdate();

System.out.println(managed.getName());
// May still hold the old name.
```

When native SQL modifies the database, the provider does not automatically update fields on existing managed instances. **Do not use a managed entity's getters to verify native SQL DML directly** without handling the synchronization gap.

### 18.3. Optimistic Locking Versions Are Not Incremented Automatically

Hand-written native SQL does not automatically follow the full `@Version` protocol that the ORM uses when updating a managed entity.

ORM-managed updates typically filter by the old version and increment it on write. Native SQL like:

```sql
UPDATE products
SET product_name = ?
WHERE id = ?;
```

**has no version predicate** and does not increment `row_version`. It can break optimistic concurrency assumptions if the ORM also updates the same table concurrently.

If native DML is truly required, design an explicit concurrency protocol:

```sql
UPDATE products
SET product_name = ?,
    row_version = row_version + 1
WHERE id = ?
  AND row_version = ?;
```

Then check the affected row count, handle conflicts, and refresh/clear ORM state appropriately. This illustrates the logic; align it with how your provider manages versions and application-wide transaction policies.

### 18.4. Lifecycle Callbacks and Cascades Cannot Be Assumed

Native `UPDATE`/`DELETE` operates at the SQL level, **not by invoking setters, `@PreUpdate`, `@PreRemove`, or cascading REMOVE across individual entities**. Database constraints, triggers, and FKs still apply per the schema.

If business logic relies on JPA lifecycle callbacks or association cascades, use entity-managed operations or handle equivalent invariants explicitly in the native DML path.

### 18.5. Flushing Before Native DML and Cleaning Up Context Afterward

A careful workflow when mixing native DML with managed entities:

1. Identify pending changes in the persistence context.
2. Call `flush` beforehand if native SQL must observe ORM changes made in the same transaction.
3. Execute the native DML.
4. Consider `refresh` on affected entities, or `clear`/`detach` where appropriate.
5. Commit or roll back the transaction properly.
6. Do not continue using stale references as if they were freshly updated.

Choose steps to fit the use case. `clear` detaches **every entity**, so do not invoke it blindly inside a large service method. When native SQL modifies versions or FKs, the risk of stale state and subsequent flush errors needs proactive handling.

## 19. `executeUpdate` vs. `getResultList`

### 19.1. SELECT

```java
List<?> rows = em.createNativeQuery(
    "SELECT sku FROM products"
).getResultList();
```

This is a native SELECT returning data.

### 19.2. UPDATE/DELETE

```java
int affected = em.createNativeQuery(
        "DELETE FROM order_lines WHERE product_id = ?1"
    )
    .setParameter(1, productId)
    .executeUpdate();
```

DML uses `executeUpdate()`, not `getResultList()`. An appropriate transaction is required for updates/deletes under JPA.

### 19.3. SQL RETURNING and Portability

Some databases like PostgreSQL support `INSERT ... RETURNING` or `UPDATE ... RETURNING`. Do not assume every JPA provider and database supports running DML with `RETURNING` via `getResultList()` or entity mapping in the same way.

If a use case relies on `RETURNING`, CTEs, stored procedures, or native upserts, verify **database dialect, JDBC/JPA provider behavior, and the result contract**. Dedicated JDBC or vendor-specific APIs can be chosen intentionally when needed.

## 20. Two `EntityManager` Instances and Independent Transactions

### 20.1. Same Row, Two Managed Instances in Separate Contexts

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    Product p1 = (Product) em1.createNativeQuery(
            "SELECT p.* FROM products p WHERE p.id = ?1",
            Product.class
        )
        .setParameter(1, 10L)
        .getSingleResult();

    Product p2 = (Product) em2.createNativeQuery(
            "SELECT p.* FROM products p WHERE p.id = ?1",
            Product.class
        )
        .setParameter(1, 10L)
        .getSingleResult();

    System.out.println(p1 == p2);       // false in separate contexts.
    System.out.println(em1.contains(p1)); // true
    System.out.println(em2.contains(p2)); // true
    System.out.println(em1.contains(p2)); // false
} finally {
    em1.close();
    em2.close();
}
```

This assumes two application-managed `EntityManager` instances with separate persistence contexts. Having the same ID does not make an instance managed in another context.

### 20.2. Outside the Context: Entities Become Detached

```java
Product product;

EntityManager em = emf.createEntityManager();
try {
    product = (Product) em.createNativeQuery(
            "SELECT p.* FROM products p WHERE p.id = ?1",
            Product.class
        )
        .setParameter(1, 10L)
        .getSingleResult();
} finally {
    em.close();
}

// At this point product is still a Java object, but it is no longer
// tracked by the closed persistence context.
```

Do not conclude that a “native entity is permanently managed”. Managed state exists only **within the persistence context's scope**. Once the context closes, the entity becomes detached. Modifying it in another request will not automatically flush to the database.

### 20.3. DTOs Are Not “Detached” in the JPA Entity Lifecycle Sense

When a `ProductSummary` is returned from a service, it remains an ordinary Java object. There is no need to call `detach`, and it has no new/managed/removed states in an entity lifecycle. The term “detached” applies to **entity instances that were once managed**, not every DTO crossing a transaction boundary.

## 21. `getSingleResult`, Row Counts, and Error Handling

### 21.1. One Row vs. No Row

```java
Product product = (Product) em.createNativeQuery(
        "SELECT p.* FROM products p WHERE p.id = ?1",
        Product.class
    )
    .setParameter(1, id)
    .getSingleResult();
```

If there are no rows, JPA can throw `NoResultException`. If there are multiple rows due to SQL/JOIN logic or invalid assumptions, `NonUniqueResultException` may occur.

A variant that handles “product not found” explicitly:

```java
@SuppressWarnings("unchecked")
List<Product> products = em.createNativeQuery(
        "SELECT p.* FROM products p WHERE p.id = ?1",
        Product.class
    )
    .setParameter(1, id)
    .setMaxResults(1)
    .getResultList();

Product product = products.isEmpty() ? null : products.get(0);
```

`setMaxResults(1)` intentionally caps results at one; it **does not prove** whether the SQL intrinsically returns one or many rows. With `WHERE id = ?` on a valid PK, row cardinality is enforced by the PK constraint.

### 21.2. Matching the Expected Output Shape

Common mistake:

```java
Product product = (Product) em.createNativeQuery(
    "SELECT sku, product_name FROM products"
).getSingleResult();
```

There is no entity mapping; casting `Object[]` to `Product` fails.

Another mistake:

```java
Object[] row = (Object[]) em.createNativeQuery(
    "SELECT sku FROM products WHERE id = ?1"
).setParameter(1, 10L).getSingleResult();
```

Only one column is selected, so the result is typically `String`, not `Object[]`.

The fix is not stronger casting, but **aligning with the query's actual mapping contract**.

### 21.3. Nulls in Scalar Columns

If a query returns `NULL`:

```java
Object value = em.createNativeQuery(
    "SELECT nullable_column FROM some_table WHERE id = ?1"
).setParameter(1, id).getSingleResult();
```

`value` can be null. With constructor mapping, DTO parameter types must permit null or apply `COALESCE`/normalization. Do not cast null to a primitive or invoke methods on potentially null values without checks.

## 22. Organizing Repository Methods by Return Target

### 22.1. Two Clearly Named Methods

A repository using `EntityManager` can provide:

```java
public final class ProductNativeRepository {

    private final EntityManager em;

    public ProductNativeRepository(EntityManager em) {
        this.em = em;
    }

    public Product findManagedEntity(long id) {
        @SuppressWarnings("unchecked")
        List<Product> results = em.createNativeQuery(
                "SELECT p.* FROM products p WHERE p.id = ?1",
                Product.class
            )
            .setParameter(1, id)
            .getResultList();

        return results.isEmpty() ? null : results.get(0);
    }

    public ProductSummary findSummary(long id) {
        @SuppressWarnings("unchecked")
        List<Object[]> rows = em.createNativeQuery(
                "SELECT id, sku, product_name, unit_price " +
                "FROM products WHERE id = ?1"
            )
            .setParameter(1, id)
            .getResultList();

        if (rows.isEmpty()) {
            return null;
        }

        Object[] row = rows.get(0);
        return new ProductSummary(
            ((Number) row[0]).longValue(),
            (String) row[1],
            (String) row[2],
            (BigDecimal) row[3]
        );
    }
}
```

This assumes `ProductSummary` is the record from the earlier section, and imports `jakarta.persistence.EntityManager`, `java.util.List`, and `java.math.BigDecimal`.

The difference is explicit in the method names:

- `findManagedEntity`: caller receives an entity capable of participating in the JPA lifecycle while the context remains open.
- `findSummary`: caller receives a **standalone data snapshot** strictly for reading.

Avoid a generic `queryProduct` method that returns a managed entity in one branch and `Object[]` in another. An unclear contract invites unintended updates or `ClassCastException`.

### 22.2. When to Choose a Managed Entity

Suitable when the service needs to:

- Execute domain operations on the entity inside a transaction.
- Mutate state and let JPA dirty checking synchronize changes.
- Use mapped associations or entity graphs.
- Enforce `@Version` and lifecycle rules.
- Pass the managed instance to other ORM operations in the same context.

If reading by primary key without specialized SQL, **`em.find(Product.class, id)` can be simpler than native SQL**.

### 22.3. When to Choose a DTO/Scalar

Suitable when:

- Displaying only a subset of columns.
- Queries use aggregates, window functions, unions, or CTEs.
- Data combines multiple tables without a corresponding single entity.
- You want to ensure read models cannot be mutated and dirty-checked.
- Results require a stable API response contract.
- Only IDs, names, or statistics are needed without initializing an entity graph.

**DTOs are not always faster than entities in every scenario**, though DTOs give you control over selected columns and avoid entity management overhead when only read data is needed.

## 23. Caching, Query Hints, and Consistency

### 23.1. L1 Cache: Persistence Context

When native SQL returns a managed `Product`, JPA must preserve identity within the context. If `Product` ID 10 is already loaded, the query may return the existing instance, causing Java state to diverge from newer database values modified directly.

### 23.2. L2 Cache: Shared Cache

Some providers enable a shared second-level cache. Opening a new `EntityManager` avoids the old L1 cache, yet does not prove the underlying table was hit if the provider reads from L2.

Standard hint example to bypass the shared cache when appropriate:

```java
import jakarta.persistence.CacheRetrieveMode;

Product product = em.find(
    Product.class,
    10L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
```

Requires importing `java.util.Map`. This hint targets **shared cache retrieval**; it does not force an entity already managed in L1 to execute a fresh SELECT on `find`. For native queries, how hints and cache policies apply also depends on the provider and query.

### 23.3. Native SQL Scalars Clarify the Database View

A native `SELECT product_name ...` returning a scalar avoids reading stale getters from a cached entity. Still, results remain governed by **transaction isolation**, snapshots, and the target DB source.

If the application writes to a primary and reads from a replica, a scalar SQL query on the replica can observe stale data due to replication lag. Be clear whether you are checking **in-memory state**, **flushed SQL state**, or **committed state on the authoritative source**.

### 23.4. When You Already Have a Managed Entity and Need a Read-Only Response

You can map the managed entity to a DTO:

```java
Product managed = em.find(Product.class, id);

ProductSummary summary = new ProductSummary(
    managed.getId(),
    managed.getSku(),
    managed.getName(),
    managed.getUnitPrice()
);
```

The DTO itself is standalone, yet its **data source** can still be a stale entity in L1. Creating a DTO does not make the underlying data fresher.

To query reports independently of the identity map, write a scalar/ConstructorResult SQL projection directly. To verify committed state, read after commit using an appropriate transaction and connection.

## 24. Native SQL and Portability

### 24.1. SQL Dialect Depends on the Database

Native queries unlock:

- Window functions like `ROW_NUMBER()`.
- CTEs using `WITH`.
- Database-specific JSON operators and aggregates.
- Vendor-specific pagination/locking clauses.
- Database-specific advanced DML.

However, these are **not necessarily portable** across PostgreSQL, MySQL, SQL Server, Oracle, and other RDBMSs.

### 24.2. Result-Set Mapping Is Its Own Contract

Even if an SQL query runs on a new database, column aliases and types must match the mapping:

```java
@ColumnResult(name = "line_count", type = Long.class)
```

If the SQL changes to:

```sql
COUNT(ol.id) AS total_lines
```

while the mapping still expects `line_count`, the provider can fail to find the column. Keep SQL and mapping updated together.

### 24.3. Named Parameters in Native SQL Can Be Less Portable Than Positional Parameters

JPA provides `setParameter`, yet **named parameters in native SQL** are not guaranteed uniformly across every provider and specification generation. When portability is a priority, use positional parameters (`?1`) or a provider-supported mechanism that has been explicitly verified.

Do not place `?` placeholders randomly in SQL expecting identical binding behavior if a provider imposes specific rules; follow the syntax supported by your JPA version, provider, and database.

### 24.4. Do Not Bind Identifiers as Values

Parameter binding is meant for **values**:

```java
em.createNativeQuery(
    "SELECT p.* FROM products p WHERE p.sku = ?1",
    Product.class
).setParameter(1, sku);
```

You cannot use parameters to substitute table or column names such as:

```sql
SELECT * FROM ?1 ORDER BY ?2
```

If the application needs dynamic sort columns or table selection for reporting modes, use an **application-controlled whitelist of valid identifiers**, never concatenating untrusted raw input into SQL. Native SQL is not immune to SQL injection.

## 25. Transactions and Standalone Read Data

### 25.1. Managed Entities Need a Transaction for Writes

A native entity SELECT can be executed to read data, but persisting changes cleanly via flush/commit requires an active transaction boundary.

```java
em.getTransaction().begin();

try {
    Product product = (Product) em.createNativeQuery(
            "SELECT p.* FROM products p WHERE p.id = ?1",
            Product.class
        )
        .setParameter(1, 10L)
        .getSingleResult();

    product.changePrice(new BigDecimal("990000.00"));
    em.flush();
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
```

In Spring or Jakarta EE, transactions are typically managed by the framework/container; do not mix `RESOURCE_LOCAL` and `JTA` transaction models.

### 25.2. Standalone DTOs Do Not Need Dirty Checking

When a native query returns DTOs, it can run inside an appropriate read-only transaction, and modifying the DTO will not persist changes automatically.

```java
ProductSummary summary = repository.findSummary(10L);

// To update data, invoke a separate command/use case;
// do not expect mutating summary to emit an UPDATE.
```

HTTP/controller layers are generally safer when receiving only DTOs because entity-management semantics do not leak across requests.

### 25.3. Post-Commit Verification Using a Fresh Context

An intentional integration-testing flow:

```text
Writer EntityManager
  |
  +-- begin transaction
  +-- native entity SELECT -> managed Product
  +-- modify Product via domain method
  +-- flush
  +-- commit succeeds
  +-- close

Fresh Reader EntityManager
  |
  +-- start appropriate read transaction
  +-- native scalar SELECT / DTO query
  +-- compare values from DB source
  +-- end transaction / close
```

Calling `createNativeQuery(sql, Product.class)` again on the still-open writer **is not an independent read check**, because the identity map can return the exact same `Product` instance.

## 26. Testing Both Result Forms

### 26.1. Testing Entity Mapping and Managed State

Assuming test setup seeded `Product` ID 10 in the test database:

```java
@Test
void nativeEntityResultIsManaged() {
    Product product = (Product) em.createNativeQuery(
            "SELECT p.* FROM products p WHERE p.id = ?1",
            Product.class
        )
        .setParameter(1, 10L)
        .getSingleResult();

    assertTrue(em.contains(product));

    Product same = em.find(Product.class, 10L);
    assertSame(product, same);
}
```

These assertions confirm entity result semantics within the current context. They **do not prove the transaction committed**.

### 26.2. Testing That a Scalar Is Not an Entity

```java
@Test
void nativeScalarResultIsIndependentValue() {
    Object value = em.createNativeQuery(
            "SELECT sku FROM products WHERE id = ?1"
        )
        .setParameter(1, 10L)
        .getSingleResult();

    assertInstanceOf(String.class, value);
    assertEquals("KB-001", value);
}
```

`assertInstanceOf` requires a JUnit 5 version supporting this API; on older versions, use `assertTrue(value instanceof String)`. Do not call `em.contains(value)` on a `String`, since it is not an entity.

### 26.3. Testing That DTO Results Are Not Dirty-Checked

```java
@Test
void nativeDtoDoesNotBecomeManagedEntity() {
    ProductSalesSummary result =
        (ProductSalesSummary) em.createNativeQuery(
                "SELECT p.sku AS sku, " +
                "COUNT(ol.id) AS order_line_count " +
                "FROM products p " +
                "LEFT JOIN order_lines ol ON ol.product_id = p.id " +
                "WHERE p.id = ?1 " +
                "GROUP BY p.id, p.sku",
                "ProductSalesSummaryMapping"
            )
            .setParameter(1, 10L)
            .getSingleResult();

    assertEquals("KB-001", result.sku());
    // ProductSalesSummary is a DTO/record with no entity lifecycle.
}
```

In real tests, sample data must be seeded and `ProductSalesSummaryMapping` must be registered in the persistence unit.

### 26.4. Testing Read-Back After Native UPDATE

```java
@Test
void nativeUpdateDoesNotRefreshExistingManagedState() {
    Product product = em.find(Product.class, 10L);
    String before = product.getName();

    em.createNativeQuery(
            "UPDATE products SET product_name = ?1 WHERE id = ?2"
        )
        .setParameter(1, "Name from native SQL")
        .setParameter(2, 10L)
        .executeUpdate();

    String sqlValue = (String) em.createNativeQuery(
            "SELECT product_name FROM products WHERE id = ?1"
        )
        .setParameter(1, 10L)
        .getSingleResult();

    assertEquals("Name from native SQL", sqlValue);
    // product.getName() may still retain the old value.
    // Do not treat assertEquals(before, product.getName()) as a portable
    // guarantee across all setups; verify the required semantics explicitly.
}
```

Tests must run inside an appropriate write transaction with proper rollback/cleanup afterward. To conclude data **is committed**, open a new read transaction after the writer commits.

## 27. Common Misconceptions

| Claim | Accurate understanding |
|---|---|
| “Native SQL always returns standalone, unmanaged objects.” | Native entity mapping via `Product.class` or `EntityResult` returns managed entities in the context. |
| “Returning all entity columns causes JPA to build an entity automatically.” | Without a mapping declaration, queries normally return scalars/`Object[]`. |
| “Having `@SqlResultSetMapping` means the result is a managed entity.” | Check whether the mapping uses `EntityResult`, `ColumnResult`, or `ConstructorResult`. |
| “If `Object[]` contains a `Product`, the whole array is managed.” | Only the entity-mapped `Product` element is managed; other scalars remain standalone. |
| “A DTO has an ID, so it can be passed to `merge` in JPA.” | A DTO is not an entity; apply its data onto a managed entity in a controlled manner. |
| “Calling a native SELECT again always refreshes the entity.” | The identity map may return the existing managed instance; use `refresh` or a separate read-back. |
| “Mapping an entity only needs `id` and `name`.” | Native entity queries need a result set complete enough for the entity's metadata, including `@Version`/mapped fields. |
| “Native JOIN queries always avoid duplicates.” | 1-to-N JOINs can multiply rows; the identity map does not deduplicate the result list. |
| “`COUNT(*)` always returns `Integer`.” | Drivers/providers can return another `Number` type; handle numeric types properly. |
| “`ConstructorResult` makes DTOs managed.” | `ConstructorResult` instantiates result objects; it does not turn DTOs into managed entities. |
| “Changing `row[1]` in `Object[]` triggers an UPDATE.” | Value arrays have no dirty checking. |
| “Native UPDATE refreshes all managed entities.” | Direct SQL can leave the persistence context stale. |
| “Native DML triggers `@PreUpdate`/`@PreRemove`.” | It bypasses per-entity lifecycle callbacks unlike ORM-managed operations. |
| “Native UPDATE automatically honors `@Version`.” | You must implement version checks/increments yourself in manual SQL. |
| “`clear()` also wipes all shared caches.” | `clear()` only detaches entities from L1; L2 has its own mechanisms. |
| “A native scalar after `flush` proves commit.” | Scalars read within the current transaction; `flush` is not `commit`. |
| “Opening a new `EntityManager` always reads the primary table.” | Shared cache, read replicas, and transaction isolation still apply. |
| “Native SQL lets you bind a table name with `?1`.” | Parameters bind values; dynamic identifiers require whitelisting. |
| “DTO queries are always faster than entity queries.” | Performance depends on columns, query plans, caching, and workload; there is no absolute guarantee. |
| “`createNativeQuery` returns `TypedQuery<Product>`.” | The API typically returns `Query`; cast elements according to the declared mapping. |

## 28. Mapping Strategy Decision Table

| Use case goal | Starting choice | Why |
|---|---|---|
| Load `Product` to modify in a transaction | `em.find`, JPQL entity query, or `createNativeQuery(sql, Product.class)` | Needs a managed entity and dirty checking |
| Load `Product` using vendor SQL while keeping it managed | `createNativeQuery(sql, Product.class)` or `@EntityResult` | Maps via entity metadata |
| Return SKU/name for an API | Native scalar projection or DTO | No entity lifecycle needed |
| Return total number of `Product` rows | Scalar `COUNT(*)` via `Number` | Avoids pointless entity instantiation |
| Report `OrderLine` metrics per `Product` | `@ConstructorResult` DTO or `Object[]` mapper | Result is an aggregate, not a single `Product` entity |
| SQL uses aliases differing from entity column names | `@FieldResult` inside `@EntityResult` | Maps aliases to Java properties |
| One `Product` paired with a count | Combined `EntityResult` + `ColumnResult` mapping | Entity element is managed; scalar is standalone |
| Immutable read model | Record/DTO | Prevents accidental mutation of managed entities |
| Bulk optimized SQL UPDATE | Native `executeUpdate` with clear version/cache/transaction policy | DML does not automatically track entity lifecycle |
| Verify committed SQL state on source DB | Native scalar/JDBC in a fresh reader | Does not merely read objects from L1 |
| Multi-table native query with colliding column names | Clear aliases, `FieldResult`, or DTO | Avoids ambiguous result mapping |

## 29. Practice Exercises

### Exercise 1 — Same SQL Table, Two Result Forms

For `Product` ID 10, run:

```java
em.createNativeQuery(
    "SELECT p.* FROM products p WHERE p.id = ?1",
    Product.class
);
```

and:

```java
em.createNativeQuery(
    "SELECT p.id, p.sku, p.product_name " +
    "FROM products p WHERE p.id = ?1"
);
```

Observe the returned Java types, `em.contains` behavior on the entity, and how the raw query returns `Object[]`. Explain why querying the same table does not imply the same lifecycle.

### Exercise 2 — Checking Managed Identity

Load `Product` ID 10 using `em.find` and then via a native `Product.class` query within the same `EntityManager`. Compare the two references using `==` and `em.contains`.

Then open a second `EntityManager`, load the same `Product`, and distinguish persistent identity from Java object identity.

### Exercise 3 — Dirty Checking on a Native Entity

Inside a transaction, load a `Product` with a native entity query, call `rename`, `flush`, and commit. Open a fresh reader context and read the `product_name` column.

Compare this with mutating an element in `Object[]` or modifying a mutable DTO and committing. Why does only one of those emit an automatic `UPDATE`?

### Exercise 4 — Missing Columns in Entity Mapping

Try `createNativeQuery("SELECT id, sku FROM products", Product.class)` and observe how the provider responds. Review `Product`'s metadata including `unitPrice` and `@Version`.

Explain why partial projections should use DTOs rather than requesting incomplete managed entities.

### Exercise 5 — `ColumnResult` and `ConstructorResult`

Create two mappings:

1. An `@SqlResultSetMapping` with two `ColumnResult` entries.
2. An `@SqlResultSetMapping` with one `ConstructorResult` targeting the `ProductSalesSummary` record.

Write SQL queries with aliases matching the annotations, inspect the shape of `getResultList()`, and verify that the DTO has no dirty checking.

### Exercise 6 — `EntityResult` and `FieldResult`

Alias the `Product` columns to `pid`, `psku`, `pname`, `price_value`, and `version_value`. Declare the matching `@FieldResult` annotations to map back to `Product`.

Compare this with casting `Object[]` to `Product`: why does JPA need result mapping metadata?

### Exercise 7 — Mixed Results

Query `ProductAndOrderLineCount` returning `Object[]`, where the first element is a managed `Product` and the second is a scalar `Long`.

Verify the `Product` identity against `em.find` and analyze why the count is not a dirty-checked property of `Product`.

### Exercise 8 — JOIN Duplicating Rows

Create a `Product` with three `OrderLine` rows. Run native SQL `SELECT p.* FROM products p JOIN order_lines ol ...` and observe the result list.

Rewrite the query using `WHERE EXISTS` or `DISTINCT` to fetch each `Product` once. Explain why the persistence context managing a single instance does not guarantee a duplicate-free list.

### Exercise 9 — Native UPDATE Causing a Stale Context

Load a `Product` via `find`, then run a native `UPDATE products SET product_name = ...` in the same transaction. Compare:

- `product.getName()`.
- Native scalar `SELECT product_name`.
- `em.refresh(product)` followed by reading the getter.

Explain which values reflect the DB inside the transaction and why that still does not prove commit.

### Exercise 10 — Optimistic Locking with Native SQL

Simulate two transactions updating a `@Version`-enabled `Product`. Compare how ORM-managed updates use the version column against a native UPDATE with only `WHERE id = ?`.

Design a native UPDATE with `WHERE id = ? AND row_version = ?`, incrementing version and checking the affected row count. Evaluate refreshing or clearing the context after DML.

### Exercise 11 — DTO API and Update Command

Build a read-only endpoint returning a `ProductSummary` record. Design an update endpoint accepting a `ProductUpdateCommand`, finding the managed `Product` by ID, and applying changes with authorization and validation.

Why should you not deserialize a DTO and pass it directly to `em.merge` as an entity?

### Exercise 12 — Post-Commit Integration Test

Write an integration test:

1. Writer transaction loads a native `Product` entity, updates its price, flushes, and commits.
2. A fresh reader transaction/context executes a native scalar SELECT against the source database.
3. Compare prices with `BigDecimal` using an explicit scale policy.
4. Verify in another test that rolling back leaves no committed changes.

Separate the conclusions “managed in context” from “committed and observed by an independent reader”.

### Exercise 13 — Optimizing Result Width

Compare two queries over a large number of `Product` rows:

- `SELECT p.*` mapped to entities.
- `SELECT p.sku, p.product_name` mapped to DTOs.

Observe the SQL, payload size transferred, execution time, and memory/persistence-context footprint. Do not claim one is always faster without measurements.

### Exercise 14 — Portability of Aliases and Data Types

Run `COUNT(*)` and a numeric aggregate through a raw native query on your target database and provider. Record the observed Java types and apply matching `ColumnResult(type=...)` annotations.

Experiment with renaming an SQL alias without updating the mapping to see why `SqlResultSetMapping` is a contract that must stay in sync with the SELECT clause.

## 30. Core Takeaways

**Native SQL does not determine whether a result is a managed entity or standalone data based on the SQL text alone.** The decisive factor is **how the result set is mapped**:

- `createNativeQuery(sql, Product.class)` or `@EntityResult` returns **managed entities** inside the corresponding persistence context.
- `createNativeQuery(sql)` without an entity mapping typically returns **scalars/`Object[]`**.
- `@ColumnResult` returns **column values**.
- `@ConstructorResult` creates **standalone DTO/read models** when the target class is not an entity.
- Combined mappings can return `Object[]` containing **both managed entities and scalars**, each carrying its own lifecycle semantics.

Managed entities participate in the identity map, dirty checking, and JPA lifecycle; DTOs/scalars only carry data and are **not automatically flushed** when edited. Similarly, entity-mapped native SELECTs do **not automatically refresh** already-managed instances, and native UPDATE/DELETE statements can leave the persistence context stale while bypassing ORM callbacks, cascades, and `@Version` checks.

Always start from intent: **do you need to modify an entity inside a transaction, or simply return data for an API or report?** From there, choose either entity mapping or scalar/DTO projection, keep aliases and result types consistent, define transaction and caching behavior clearly, and use an independent read when verifying persisted database state.
