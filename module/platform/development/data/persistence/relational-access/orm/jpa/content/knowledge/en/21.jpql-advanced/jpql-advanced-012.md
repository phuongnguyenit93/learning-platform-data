# Direct Result Mapping with DTO Constructor Expressions in JPQL

## 1. Problem: Queries Need Only a Few Fields, Yet the Application Loads Whole Entities

In Jakarta Persistence (JPA), the query **select p from Product p** typically returns Product entities managed in the **persistence context**. However, many screens and APIs need only a small set of columns: ID, SKU, name, category name, price, or a few statistics.

For example, a product listing showing only:

~~~text
+------+----------+------------------+----------------+-----------+
| ID   | SKU      | Name             | Category       | Price     |
+------+----------+------------------+----------------+-----------+
| 101  | KB-001   | Mechanical Key   | Accessories    | 890000.00 |
| 102  | MS-002   | Wireless Mouse   | Accessories    | 320000.00 |
+------+----------+------------------+----------------+-----------+
~~~

If you use:

~~~java
List<Product> products = em.createQuery(
    "select p from Product p",
    Product.class
).getResultList();
~~~

the application may have to materialize Product as an entity, manage identity, track state, and potentially trigger additional association loads when reading the category. To return the API response, the service often converts Product into a DTO anyway.

JPA offers another approach: **JPQL constructor expressions**, or **direct DTO constructor expressions**:

~~~jpql
select new com.example.catalog.dto.ProductRow(
    p.id,
    p.sku,
    p.name,
    c.name,
    p.price
)
from Product p
left join p.category c
~~~

The provider evaluates the expressions in the SELECT list and calls the **matching constructor** of ProductRow to instantiate each result object. There is no need to extract every `Object[]` element manually and cast it.

> Core focus of this lesson: use **SELECT NEW** in JPQL to map query results directly into DTOs, accurately understand constructor signatures, JOINs, collections, `GROUP BY`, pagination, and the limits of this projection technique.

## 2. What Is a DTO and Why Use It in Queries?

A **Data Transfer Object (DTO)** is an object describing data transferred between layers or returned for a specific use case. A DTO **does not need** `@Entity` and normally has no lifecycle management relationship with the persistence context.

Example:

~~~java
package com.example.catalog.dto;

import java.math.BigDecimal;

public record ProductRow(
    Long id,
    String sku,
    String name,
    String categoryName,
    BigDecimal price
) {}
~~~

This is a **Java record** (Java 16+). A record provides a constructor accepting its components in the exact declared order, along with accessors like `id()`, `sku()`, and `name()`. In older Java versions, a regular class with a matching constructor can be used.

DTOs can provide clear benefits:

- **Select exact data:** avoid dragging unused columns and associations into list queries.
- **Clear API contract:** avoid exposing all internal attributes and relationships of an entity.
- **No dirty checking for the DTO itself:** the DTO is just a Java object, not a managed entity.
- **Less boilerplate mapping code:** JPQL builds DTOs directly instead of returning `Object[]` and calling `new` manually.
- **Easy screen-specific optimization:** each query can pick the exact JOINs, filters, and aggregates it needs.

DTOs are not an automatic cure for every performance problem. If the SELECT still pulls many columns, joins improperly, returns millions of rows, or lacks indexes, a constructor expression will not magically make the system fast.

## 3. Example Entity Model

We use `Product` belonging to a `Category`; a `Category` can have many `Product`s.

~~~text
Category                           Product
--------------------               --------------------------
id (PK)              <------------- category_id (FK)
name                                id (PK)
                                    sku
                                    name
                                    price
                                    status
~~~

### 3.1. Category

~~~java
package com.example.catalog.model;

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

    @Column(nullable = false, unique = true, length = 100)
    private String name;

    protected Category() {}

    public Category(String name) {
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
~~~

### 3.2. Product

~~~java
package com.example.catalog.model;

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
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 40)
    private String sku;

    @Column(nullable = false, length = 180)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private ProductStatus status;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public ProductStatus getStatus() { return status; }
    public Category getCategory() { return category; }
}
~~~

### 3.3. Enum

~~~java
package com.example.catalog.model;

public enum ProductStatus {
    ACTIVE,
    INACTIVE
}
~~~

The Java classes above assume appropriate constructors/factories exist for test data setup along with matching `EntityManagerFactory` configuration. Query examples depend only on **mapped attributes**, not on getters for every DTO field.

## 4. SELECT NEW Syntax in JPQL

Common syntax:

~~~jpql
select new full.package.NameOfDTO(
    expression1,
    expression2,
    expression3
)
from EntityName alias
where condition
~~~

Example:

~~~java
String jpql = """
    select new com.example.catalog.dto.ProductRow(
        p.id,
        p.sku,
        p.name,
        c.name,
        p.price
    )
    from Product p
    left join p.category c
    where p.status = :status
    order by p.name asc, p.id asc
    """;

List<ProductRow> rows = em.createQuery(
    jpql, ProductRow.class
).setParameter("status", ProductStatus.ACTIVE)
 .getResultList();
~~~

The Java code uses a text block (Java 15+). If targeting older Java versions, concatenate JPQL strings or use standard strings. Corresponding imports: **com.example.catalog.dto.ProductRow**, **com.example.catalog.model.ProductStatus**, **jakarta.persistence.EntityManager**, and Java collection classes.

### 4.1. Use Entity Names and Java Attributes, Not SQL Table/Column Names

In JPQL:

~~~jpql
from Product p
left join p.category c
~~~

**Product** is the JPA entity name, **category** is the mapped attribute of `Product`, and **name** is the Java attribute of `Category`. Do not write SQL such as:

~~~sql
-- This is SQL, not JPQL:
FROM products p LEFT JOIN categories c ON p.category_id = c.id
~~~

JPQL delegates turning relationship paths into JOINs according to mappings; native SQL uses physical table and column names.

### 4.2. The DTO Class Name Must Be Resolvable

In standard JPA constructor expressions, use the **fully qualified class name including package**:

~~~jpql
select new com.example.catalog.dto.ProductRow(...)
~~~

Do not expect a short name like **new ProductRow(...)** to be resolved automatically by every provider from Java imports. A JPQL string does not inherit the imports of the Java class containing it. Some frameworks/providers support extensions or query rewriting, but portable examples should use the fully qualified class name.

### 4.3. Argument Order and Types Must Match the Constructor

Sample DTO:

~~~java
public record ProductRow(
    Long id,
    String sku,
    String name,
    String categoryName,
    BigDecimal price
) {}
~~~

Corresponding SELECT list:

~~~jpql
new com.example.catalog.dto.ProductRow(
    p.id,       -- Long
    p.sku,      -- String
    p.name,     -- String
    c.name,     -- String or null
    p.price     -- BigDecimal
)
~~~

If you swap `c.name` and `p.price`, the provider cannot find a constructor matching the fourth and fifth parameter types. If you change **Long id** to **Integer id** while the entity mapping remains `Long`, the provider can likewise raise an instantiation error.

When multiple positions share the same type, the query may still run while returning **semantically swapped columns**. For example, both `sku` and `name` are `String`; swapping their order might not throw an exception, yet the DTO receives values in the wrong fields. Therefore, constructor expressions must be written and maintained in lockstep with the DTO signature.

### 4.4. The Constructor Must Be Accessible

For ordinary DTO classes, declare a **public class** with a matching **public constructor**. For example:

~~~java
package com.example.catalog.dto;

import java.math.BigDecimal;

public final class ProductRow {

    private final Long id;
    private final String sku;
    private final String name;
    private final String categoryName;
    private final BigDecimal price;

    public ProductRow(
        Long id,
        String sku,
        String name,
        String categoryName,
        BigDecimal price
    ) {
        this.id = id;
        this.sku = sku;
        this.name = name;
        this.categoryName = categoryName;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public String getCategoryName() { return categoryName; }
    public BigDecimal getPrice() { return price; }
}
~~~

This is an **alternative to the record**, not meant to declare two classes with the same name and package in the same project. A proper Java record also generates a public canonical constructor when the record itself is public.

Some Java modules use JPMS; in that setup, ensure the DTO package is accessible to the provider under module configuration. Provider reflection can be blocked by module boundaries, especially when using non-public classes or constructors.

## 5. Comparing SELECT NEW with Object[] and Tuple

### 5.1. Manual Approach with Object[]

~~~java
List<Object[]> result = em.createQuery(
    "select p.id, p.sku, p.name, c.name, p.price " +
    "from Product p left join p.category c",
    Object[].class
).getResultList();

List<ProductRow> rows = new ArrayList<>();
for (Object[] row : result) {
    rows.add(new ProductRow(
        (Long) row[0],
        (String) row[1],
        (String) row[2],
        (String) row[3],
        (BigDecimal) row[4]
    ));
}
~~~

This approach involves many casts and positional indexes. Whenever the SELECT adds or reorders columns, the mapping code easily breaks. Across many queries with varying shapes, maintaining positional indexes manually becomes even harder.

### 5.2. Approach with Tuple

~~~java
List<Tuple> result = em.createQuery(
    "select p.id as productId, p.name as productName, " +
    "p.price as price from Product p",
    Tuple.class
).getResultList();

for (Tuple row : result) {
    Long id = row.get("productId", Long.class);
    String name = row.get("productName", String.class);
    BigDecimal price = row.get("price", BigDecimal.class);
}
~~~

**Tuple** lets you read results by alias and type, which is convenient for dynamic queries. However, the service still needs to construct DTOs if the API wants strongly typed objects.

### 5.3. Approach with SELECT NEW

~~~java
List<ProductRow> rows = em.createQuery(
    "select new com.example.catalog.dto.ProductRow(" +
    "p.id, p.sku, p.name, c.name, p.price) " +
    "from Product p left join p.category c",
    ProductRow.class
).getResultList();
~~~

No intermediate `Object[]` or `Tuple` is needed **in application code**. The provider still maps the result set and instantiates the DTO internally.

| Characteristic | Entity result | Object[] | Tuple | Constructor DTO |
|---|---|---|---|---|
| Result type | JPA Entity | `Object[]` | `Tuple` | DTO/class/record |
| Entity is managed | Yes, if selecting entity | No for scalar arrays | No for scalar `Tuple` | No for the DTO itself |
| Select only a few columns | No if selecting full entity | Yes | Yes | Yes |
| Positional mapping | Not needed in service | Yes | Can read by alias | Constructor uses order |
| Cast code in service | Usually none | Heavy | Less | Minimal |
| Fit for API response | Must watch data exposure | Usually requires mapping | Usually requires mapping | Usually fits well |
| Changing query and constructor | Not applicable | Fix indexes manually | Fix aliases/mapping | Update signature and SELECT list |

**SELECT NEW does not make the DTO an entity.** Unless you explicitly annotate the DTO as `@Entity` and use it as an entity result in another mapping, a plain DTO class is just a Java object returned from the query.

## 6. Direct JOINs to Fetch Related Information

When a DTO needs the category name, JPQL can JOIN across the association:

~~~jpql
select new com.example.catalog.dto.ProductRow(
    p.id, p.sku, p.name, c.name, p.price
)
from Product p
left join p.category c
where p.status = :status
~~~

### 6.1. INNER JOIN vs. LEFT JOIN Differ

**INNER JOIN**:

~~~jpql
from Product p join p.category c
~~~

returns only Products with a matching Category satisfying the JOIN. If `Product.category` is optional and null, that Product is excluded from results.

**LEFT JOIN**:

~~~jpql
from Product p left join p.category c
~~~

retains Products without a Category; in that case, **c.name** in the projection receives **null**.

With the DTO:

~~~java
public record ProductRow(
    Long id,
    String sku,
    String name,
    String categoryName,
    BigDecimal price
) {}
~~~

`categoryName` is a **nullable String**. If the constructor enforces non-null or calls methods on `categoryName` without checking for null, the query will throw an exception on any Product lacking a Category.

### 6.2. Providing Fallback Values with COALESCE

~~~jpql
select new com.example.catalog.dto.ProductRow(
    p.id,
    p.sku,
    p.name,
    coalesce(c.name, 'Uncategorized'),
    p.price
)
from Product p left join p.category c
~~~

The **COALESCE** function returns the first non-null expression, giving the DTO a default string when Category is absent. This satisfies a UI/API contract without altering `Product.category` in the database.

### 6.3. Do Not Misplace LEFT JOIN Filters

Example:

~~~jpql
select new com.example.catalog.dto.ProductRow(
    p.id, p.sku, p.name, c.name, p.price
)
from Product p left join p.category c
where c.name = :categoryName
~~~

The condition **c.name = :categoryName** drops rows without a category, making the result **behave like an INNER JOIN** for that predicate. If uncategorized products must still be preserved, design the predicate deliberately:

~~~jpql
where c.name = :categoryName or c is null
~~~

Depending on the model/query, an `ON` condition on the JOIN or another `WHERE` structure may be used; understand `WHERE` semantics after a `LEFT JOIN` rather than assuming `LEFT JOIN` always preserves all rows regardless of `WHERE`.

### 6.4. Avoid Unintended Implicit Inner Joins

The JPQL path:

~~~jpql
select p.category.name from Product p
~~~

can trigger an **implicit inner join** according to single-valued association navigation semantics. If `Product.category` is optional and you want products without categories too, use **left join p.category c** and select **c.name** explicitly.

## 7. WHERE, Parameters, and ORDER BY with Constructor DTOs

Example query listing products by price range:

~~~java
String jpql =
    "select new com.example.catalog.dto.ProductRow(" +
    "p.id, p.sku, p.name, c.name, p.price) " +
    "from Product p left join p.category c " +
    "where p.status = :status " +
    "and p.price between :minPrice and :maxPrice " +
    "order by p.price asc, p.id asc";

List<ProductRow> rows = em.createQuery(
    jpql, ProductRow.class
).setParameter("status", ProductStatus.ACTIVE)
 .setParameter("minPrice", new BigDecimal("100000.00"))
 .setParameter("maxPrice", new BigDecimal("1500000.00"))
 .getResultList();
~~~

**Note:** parameters represent **values**, not arbitrary property names, table names, or `ORDER BY` directions. When building dynamic search APIs, never concatenate client-supplied column names or sort strings directly into JPQL without strict control. Use an allowlist of valid fields and sort directions, or use the Criteria API for complex dynamic queries.

### 7.1. Use Named Parameters

~~~jpql
where p.sku = :sku
~~~

and:

~~~java
.setParameter("sku", requestedSku)
~~~

pass typed data safely without manually escaping strings in concatenated literals. However, this does not replace validating string length, value ranges, or authorization.

### 7.2. Deterministic Ordering When Paginating

If you write only:

~~~jpql
order by p.price
~~~

two products sharing the same price have no deterministic relative order. When paginating, add a stable tie-breaker:

~~~jpql
order by p.price asc, p.id asc
~~~

to reduce the chance of products repeating or being skipped due to non-deterministic ordering. If data is modified concurrently between API calls, OFFSET pagination can still drift; consider keyset pagination and appropriate snapshot/consistency guarantees when needed.

## 8. Computed Expressions Inside Constructors

Constructor expressions are not restricted to selecting raw fields. You can pass scalar expressions compatible with JPQL and the constructor's parameter types.

### 8.1. CASE WHEN

Example DTO displaying price tiers:

~~~java
package com.example.catalog.dto;

public record ProductPriceLabel(
    Long id,
    String name,
    String priceLevel
) {}
~~~

Query:

~~~jpql
select new com.example.catalog.dto.ProductPriceLabel(
    p.id,
    p.name,
    case
        when p.price >= :premiumThreshold then 'PREMIUM'
        when p.price >= :standardThreshold then 'STANDARD'
        else 'BUDGET'
    end
)
from Product p
~~~

Passing parameters:

~~~java
List<ProductPriceLabel> rows = em.createQuery(
    jpql, ProductPriceLabel.class
).setParameter("premiumThreshold", new BigDecimal("3000000"))
 .setParameter("standardThreshold", new BigDecimal("1000000"))
 .getResultList();
~~~

`CASE` returns `String` across all branches, matching **String priceLevel**. If `CASE` branches return incompatible types, the provider or database may fail to determine a unified result type.

### 8.2. CONCAT, LOWER, and String Functions

~~~java
public record ProductSearchRow(
    Long id,
    String searchableName
) {}
~~~

~~~jpql
select new com.example.catalog.dto.ProductSearchRow(
    p.id,
    lower(concat(p.sku, ' - ', p.name))
)
from Product p
~~~

Note: supported JPQL functions depend on the Jakarta Persistence version, and some functions vary by SQL dialect when translated. For DBMS-specific functions, `FUNCTION('function_name', ...)` can be used if supported by the provider/dialect and its return type is properly resolved. **Portability is not absolute** when queries rely on extensions.

### 8.3. Numeric Expressions

Suppose `Product` has a `BigDecimal` `price` and a `BigDecimal` `discountPercent`; an estimated discounted price can be computed via arithmetic:

~~~jpql
select new com.example.catalog.dto.ProductDiscountRow(
    p.id,
    p.name,
    p.price,
    p.price * (1 - p.discountPercent / 100)
)
from Product p
~~~

This is an illustrative expression assuming `discountPercent` exists on the entity with a suitable type. When working with `BigDecimal`, check the **DBMS return type, division rules, and precision/scale**. Monetary calculations with specific rounding rules should be tested explicitly; do not assume every database rounds identically to Java `BigDecimal`.

## 9. Data Types and Constructor Resolution

The constructor signature is the most critical piece of `SELECT NEW`. JPA must resolve **argument count, order, types, and constructor accessibility**.

| JPQL Expression | Typical Java Type | Notes |
|---|---|---|
| **p.id** when `@Id Long` | `Long` | Do not substitute `Integer` |
| **p.sku**, **p.name** | `String` | Nullability depends on column/JOIN |
| **p.price** when `BigDecimal` | `BigDecimal` | Better for currency than `Double` |
| **p.status** as enum | `ProductStatus` | Not `String` unless explicitly converted |
| **count(p)** | `Long` | Do not arbitrarily use `int`/`Integer` |
| **sum(x)** on integers | `Long` per JPQL rules | Can be null if a group has no values |
| **sum(x)** on `Double`/`Float` | `Double` | Per specification |
| **sum(x)** on `BigDecimal` | `BigDecimal` | Avoid casting `BigDecimal` to `Long` |
| **avg(x)** | `Double` | Even when the input is an integer type |
| **max(x)**, **min(x)** | Comparable type of expression | Depends on the aggregated property |
| **coalesce(c.name, 'N/A')** | `String` | Matches `String` parameter |
| **case ... then 'A' else 'B' end** | `String` | Branches must be compatible |

Under JPQL semantics, **COUNT** returns `Long`; **AVG** returns `Double`; **SUM** follows type rules based on the input numeric type (`Long` for non-`BigInteger` integers, `BigInteger` for `BigInteger`, `BigDecimal` for `BigDecimal`, `Double` for floating-point types). DTO constructor parameters should match **the Java return type of the JPQL expression**, not merely the SQL column type at a glance.

### 9.1. Wrapper or Primitive?

Suppose `Category` is optional. If SELECT projects:

~~~jpql
select new com.example.catalog.dto.ProductCategoryInfo(
    p.id, c.id
)
from Product p left join p.category c
~~~

with DTO:

~~~java
public record ProductCategoryInfo(Long productId, Long categoryId) {}
~~~

`categoryId` can be null, so use **Long**. If the constructor takes primitive **long** in this position, the provider cannot pass null into a primitive without throwing an error or exhibiting undefined behavior.

For `SUM`, which can return null when no matching rows exist, DTOs should likewise use wrappers/`BigDecimal` rather than primitives unless the query guarantees non-null values.

### 9.2. Enums Do Not Automatically Become Strings

~~~java
public record ProductStatusRow(Long id, ProductStatus status) {}
~~~

~~~jpql
select new com.example.catalog.dto.ProductStatusRow(
    p.id, p.status
)
from Product p
~~~

**`@Enumerated(EnumType.STRING)`** only controls how the enum is persisted to the database; in JPQL, `p.status` still has type **ProductStatus**, not `String`. If an API response needs a `String`, the DTO can hold the enum and convert it in an API mapper, or use an explicit string expression.

### 9.3. Constructor Overloading

A class with multiple constructors:

~~~java
public ProductRow(Long id, String name) { ... }
public ProductRow(Long id, String name, BigDecimal price) { ... }
~~~

can serve multiple projections via `SELECT NEW`. However, overloads differing only in wrapper vs. primitive types or identical `String` parameter counts easily lead to confusing errors. When DTOs carry noticeably different data shapes, prefer creating **use-case-named DTOs** instead of multiple constructors that can be mis-invoked.

### 9.4. Records and Public Canonical Constructors

~~~java
public record CategoryCount(String categoryName, Long count) {}
~~~

A record generates a canonical constructor matching its components. Constructor expressions can invoke that constructor as long as the provider/JPA runtime supports Java records on the classpath. **Records do not need `@Entity`, JavaBean getters, or a no-arg constructor** to be used as DTO projections.

In JPA entities, no-arg constructors serve a distinct entity-instantiation purpose; do not confuse entity requirements with DTO record requirements.

## 10. Constructor DTOs with COUNT and GROUP BY

One of the flagship uses of `SELECT NEW` is **analytical reporting**. For example, counting products per category:

~~~java
package com.example.catalog.dto;

public record CategoryProductCount(
    Long categoryId,
    String categoryName,
    Long productCount
) {}
~~~

JPQL:

~~~jpql
select new com.example.catalog.dto.CategoryProductCount(
    c.id,
    c.name,
    count(p)
)
from Category c
left join Product p on p.category = c
group by c.id, c.name
order by c.name asc
~~~

If `Category` maps a `products` collection via `@OneToMany`, you can write instead:

~~~jpql
select new com.example.catalog.dto.CategoryProductCount(
    c.id, c.name, count(p)
)
from Category c left join c.products p
group by c.id, c.name
order by c.name asc
~~~

**These two queries represent two variants for two mapping possibilities.** The `Category` entity earlier omitted a `products` collection, so the first example uses an entity join with an `ON` condition where supported by the provider/JPA version; the second requires adding `@OneToMany(mappedBy="category")` on `Category`. For maximum compatibility with versions/providers that have incomplete unrelated-entity-join support, use association joins when the mapping exists.

### 10.1. Why Use LEFT JOIN?

**LEFT JOIN** retains Categories without Products so empty categories still appear. With **count(p)**, rows where `p` is null **are not counted**, yielding **0** for empty categories.

If you write:

~~~jpql
count(c)
~~~

over a `LEFT JOIN`, each Category with no Products still produces one `Category` row and gets counted as 1. To count products, count **p**, not **c**.

### 10.2. GROUP BY Must Include Required Non-Aggregate Expressions

In the query:

~~~jpql
select new com.example.catalog.dto.CategoryProductCount(
    c.id, c.name, count(p)
)
...
group by c.id, c.name
~~~

**c.id** and **c.name** are non-aggregated expressions, so including both in `GROUP BY` is the portable approach. Some databases allow shortening `GROUP BY` via primary-key functional dependency, but do not assume JPQL and every provider allow **group by c.id** alone when `SELECT` also contains `c.name`.

### 10.3. COUNT Returns Long

Do not declare:

~~~java
public record CategoryProductCount(
    Long categoryId,
    String categoryName,
    Integer productCount
) {}
~~~

if JPQL passes **count(p)**. The return type of `COUNT` is **Long**, so the constructor must accept `Long`. If the UI needs a smaller integer type, convert safely with overflow checking afterward rather than altering the constructor type arbitrarily.

### 10.4. HAVING in Reports

For instance, returning only Categories with at least 5 products:

~~~jpql
select new com.example.catalog.dto.CategoryProductCount(
    c.id, c.name, count(p)
)
from Category c left join c.products p
group by c.id, c.name
having count(p) >= :minimumProducts
order by count(p) desc, c.id asc
~~~

**HAVING** filters groups after aggregation; **WHERE** filters individual rows prior to `GROUP BY`. That difference directly affects the resulting counts.

## 11. Reports with SUM, AVG, MIN, MAX

Suppose an orders module has:

~~~text
Customer
  id: Long
  name: String

PurchaseOrder
  id: Long
  orderNumber: String
  customer: Customer
  lines: List<OrderLine>

OrderLine
  id: Long
  quantity: Integer
  lineAmount: BigDecimal
  order: PurchaseOrder
~~~

**lineAmount** is treated as the pre-computed business line total to avoid relying on `quantity * unitPrice` multiplication in this first example.

Order summary DTO:

~~~java
package com.example.orders.dto;

import java.math.BigDecimal;

public record OrderSalesSummary(
    Long orderId,
    String orderNumber,
    String customerName,
    Long lineCount,
    BigDecimal amount
) {}
~~~

Query:

~~~jpql
select new com.example.orders.dto.OrderSalesSummary(
    o.id,
    o.orderNumber,
    c.name,
    count(l),
    coalesce(sum(l.lineAmount), :zero)
)
from PurchaseOrder o
join o.customer c
left join o.lines l
group by o.id, o.orderNumber, c.name
order by o.id desc
~~~

And Java:

~~~java
List<OrderSalesSummary> summaries = em.createQuery(
    jpql, OrderSalesSummary.class
).setParameter("zero", BigDecimal.ZERO)
 .getResultList();
~~~

Explanation:

- **join o.customer c** fetches the customer name. If an order can lack a Customer yet must still appear, consider `LEFT JOIN`.
- **left join o.lines l** preserves Orders with zero lines.
- **count(l)** counts actual order lines, returning `Long`.
- **sum(l.lineAmount)** totals the amounts, returning `BigDecimal` when the field is `BigDecimal`.
- **coalesce(sum(...), :zero)** turns null sums into `BigDecimal.ZERO` for empty orders.
- **group by** produces one group per order and customer name.

### 11.1. COUNT and SUM Can Multiply Due to Additional JOINs

Suppose a `PurchaseOrder` has 3 `OrderLine`s and 2 `Coupon`s; joining both simultaneously:

~~~jpql
from PurchaseOrder o
left join o.lines l
left join o.coupons c
~~~

since both associations are to-many, SQL produces **3 × 2 = 6 rows** for a single Order. Then **count(l) = 6** and **sum(l.lineAmount)** is doubled.

This is not a DTO constructor flaw; the root cause is **JOIN cardinality** prior to `GROUP BY`.

Fixes:

- Only JOIN associations that are truly required.
- Separate line and coupon aggregations into distinct queries or pre-aggregated queries.
- Use `count(distinct l.id)` when counting distinct lines makes semantic sense.
- For `SUM`, **sum(distinct l.lineAmount)** is usually **not equivalent** to summing all lines because two valid lines can share the same amount; never use it mechanically as a fix for row multiplication.
- Consider native SQL/subqueries/CTEs or summary tables for complex reporting after weighing portability.

### 11.2. AVG Returns Double

DTO:

~~~java
public record CategoryAveragePrice(
    Long categoryId,
    Double averagePrice
) {}
~~~

JPQL:

~~~jpql
select new com.example.catalog.dto.CategoryAveragePrice(
    c.id,
    avg(p.price)
)
from Category c
left join c.products p
group by c.id
~~~

**AVG** in JPQL has type `Double`. For monetary reports needing strict precision, consider computing the average in `BigDecimal` after retrieving `SUM` and `COUNT`, or use appropriate SQL with controlled rounding.

If a group contains 0 Products, `AVG` can return null, so the DTO accepts **Double** wrapper instead of primitive **double**.

### 11.3. Aggregate Results Are Not Entities

An `OrderSalesSummary` is neither a `PurchaseOrder` nor an `OrderLine` entity. Doing:

~~~java
OrderSalesSummary row = summaries.get(0);
// row is an immutable record; it is not a managed entity.
~~~

will never make the ORM update `PurchaseOrder`. If an API needs to modify order status, the application must **load the managed entity by ID**, verify permissions/version, and run domain logic inside a transaction.

## 12. DISTINCT When Querying Across One-to-Many Relationships

Given a Product with multiple tags:

~~~text
Product #101
  tags = [Tag("java"), Tag("jpa"), Tag("hibernate")]
~~~

Query:

~~~jpql
select new com.example.catalog.dto.ProductSimpleRow(
    p.id, p.name
)
from Product p join p.tags t
where t.name like :pattern
~~~

If multiple Tags match the pattern, the same Product appears **multiple times** in the DTO list because the JOIN generates one row per matching Product–Tag pair.

### 12.1. SELECT DISTINCT on Scalar DTOs

~~~jpql
select distinct new com.example.catalog.dto.ProductSimpleRow(
    p.id, p.name
)
from Product p join p.tags t
where t.name like :pattern
~~~

**DISTINCT** asks to eliminate duplicate results per query semantics. How the provider handles `DISTINCT` with constructor expressions may involve SQL `DISTINCT` or result deduplication; inspect actual generated SQL when performance matters.

**Important:** Do not assume `DISTINCT` on a constructor expression always uses **`DTO.equals()`** like a Java `HashSet`. `DISTINCT` semantics depend on the selected projection expressions and how JPQL/the provider executes them. Two DTOs differing in any projected column remain distinct results.

### 12.2. Avoid the JOIN Using EXISTS When Only Filtering

If you do not need Tag fields in the DTO and only want Products having a matching Tag, use `EXISTS`:

~~~jpql
select new com.example.catalog.dto.ProductSimpleRow(
    p.id, p.name
)
from Product p
where exists (
    select t.id
    from p.tags t
    where t.name like :pattern
)
~~~

When `p.tags` is mapped, **EXISTS** expresses "at least one matching Tag exists" without multiplying each Product into multiple outer rows. The provider translates it to SQL per dialect. This technique commonly avoids needing `DISTINCT` over rows expanded solely for filtering.

### 12.3. DISTINCT Does Not Fix Duplicate Database Links

If a join table contains duplicate links violating business invariants, `DISTINCT` only hides duplicates in the query output. Prevent bad data with proper **UNIQUE constraints / PRIMARY KEYs** on the join table rather than relying on DTO `DISTINCT`.

## 13. A Single Constructor Expression Does Not Populate a Nested List

A frequent requirement is:

~~~java
public record OrderDetail(
    Long id,
    String number,
    List<OrderLineRow> lines
) {}
~~~

Can a single standard JPQL constructor expression automatically group all lines into `List<OrderLineRow>` and pass it to `OrderDetail`'s constructor?

**Normally, no.** JPQL `SELECT NEW` constructs one DTO object from **one projection row**. It is not a nested object-graph grouping language that turns arbitrary rows into nested Java collections.

### 13.1. Why Doesn't JOIN Build a Collection Automatically?

Suppose the query is:

~~~jpql
select new com.example.orders.dto.OrderLineFlatRow(
    o.id, o.orderNumber, l.id, l.sku, l.quantity
)
from PurchaseOrder o left join o.lines l
where o.id = :orderId
order by l.id
~~~

An order with 3 lines produces **3 flat `OrderLineFlatRow` instances**, sharing `orderId` with different `lineId`s:

~~~text
OrderLineFlatRow(100, "PO-1", 501, "KB-01", 1)
OrderLineFlatRow(100, "PO-1", 502, "MS-01", 2)
OrderLineFlatRow(100, "PO-1", 503, "PAD-03", 1)
~~~

The provider **will not automatically group those three objects into one `OrderDetail` containing a `List`** merely because `OrderDetail`'s constructor has a `List` parameter.

### 13.2. Solution A: Two Queries Combined in Java

First define header, line, and detail DTOs:

~~~java
public record OrderHeaderRow(Long id, String number) {}
public record OrderLineRow(Long id, String sku, int quantity) {}
public record OrderDetail(
    Long id,
    String number,
    List<OrderLineRow> lines
) {}
~~~

Query the header:

~~~java
OrderHeaderRow header = em.createQuery(
    "select new com.example.orders.dto.OrderHeaderRow(" +
    "o.id, o.orderNumber) " +
    "from PurchaseOrder o where o.id = :id",
    OrderHeaderRow.class
).setParameter("id", orderId)
 .getSingleResult();
~~~

Query the children:

~~~java
List<OrderLineRow> lines = em.createQuery(
    "select new com.example.orders.dto.OrderLineRow(" +
    "l.id, l.sku, l.quantity) " +
    "from OrderLine l where l.order.id = :id order by l.id",
    OrderLineRow.class
).setParameter("id", orderId)
 .getResultList();

OrderDetail detail = new OrderDetail(
    header.id(),
    header.number(),
    List.copyOf(lines)
);
~~~

This is simple when fetching **one order detail**. Both header and lines use clean projections. If consistency between the two queries matters, execute them inside a transaction with suitable isolation; otherwise another transaction could modify lines between the two SELECTs.

### 13.3. Solution B: Flat Query and Group by ID

When fetching multiple orders, create a Flat DTO and group in the service:

~~~java
public record OrderLineFlatRow(
    Long orderId,
    String orderNumber,
    Long lineId,
    String sku,
    Integer quantity
) {}
~~~

With `LEFT JOIN`, an Order with zero lines yields a row where **`lineId`, `sku`, and `quantity` are all null**. Hence the DTO uses `Integer` wrapper for `quantity` rather than `int`.

Mapping code:

~~~java
Map<Long, List<OrderLineRow>> linesByOrder = new LinkedHashMap<>();
Map<Long, String> numberByOrder = new LinkedHashMap<>();

for (OrderLineFlatRow flat : rows) {
    numberByOrder.putIfAbsent(flat.orderId(), flat.orderNumber());
    linesByOrder.computeIfAbsent(
        flat.orderId(), ignored -> new ArrayList<>()
    );

    if (flat.lineId() != null) {
        linesByOrder.get(flat.orderId()).add(new OrderLineRow(
            flat.lineId(), flat.sku(), flat.quantity()
        ));
    }
}

List<OrderDetail> details = new ArrayList<>();
for (Map.Entry<Long, String> entry : numberByOrder.entrySet()) {
    details.add(new OrderDetail(
        entry.getKey(),
        entry.getValue(),
        List.copyOf(linesByOrder.get(entry.getKey()))
    ));
}
~~~

This example assumes `rows` is a fetched `List<OrderLineFlatRow>` and the DTOs are declared in the appropriate package. Watch out for row counts growing rapidly if returning too many orders or joining multiple collections.

### 13.4. Paginate Parents First, Fetch Children Afterward

For large lists of orders, never paginate directly over **order × line rows** and group afterward; a page of 20 JOIN rows does not equal 20 Orders.

Typical flow:

1. **Query 1:** fetch 20 `OrderHeaderRow`s or IDs of 20 Orders using filtering and deterministic sorting.
2. **Query 2:** fetch `OrderLineRow`s for those page `orderId`s using `IN :orderIds`.
3. **Assemble DTOs** preserving the order from page 1.

This is the **page parents, then batch-fetch children** pattern. It avoids N+1 queries and preserves "20 orders per page" semantics. If total order count is needed, run a separate count query.

## 14. DTO Pagination with setFirstResult/setMaxResults

Constructor expressions return **TypedQuery**, so standard JPA pagination works directly:

~~~java
int pageNumber = 2;
int pageSize = 20;

List<ProductRow> page = em.createQuery(
    "select new com.example.catalog.dto.ProductRow(" +
    "p.id, p.sku, p.name, c.name, p.price) " +
    "from Product p left join p.category c " +
    "where p.status = :status " +
    "order by p.name asc, p.id asc",
    ProductRow.class
).setParameter("status", ProductStatus.ACTIVE)
 .setFirstResult(pageNumber * pageSize)
 .setMaxResults(pageSize)
 .getResultList();
~~~

**setFirstResult()** takes a 0-based start offset, and **setMaxResults()** caps the maximum rows returned. Always validate `pageNumber`, `pageSize`, integer overflow, and maximum page size bounds from API inputs rather than trusting client input blindly.

### 14.1. Count Queries Are Separate Queries

If the API needs **totalElements**:

~~~java
Long total = em.createQuery(
    "select count(p) from Product p where p.status = :status",
    Long.class
).setParameter("status", ProductStatus.ACTIVE)
 .getSingleResult();
~~~

The count query must share the same filter logic as the data query. If the data query joins a to-many association for filtering and multiplies rows per Product, the count query may need **count(distinct p.id)** or `EXISTS` so it counts **Products**, not joined rows.

### 14.2. DTOs Do Not Prevent Page Drift

If a new product is inserted near the start of the list between page 1 and page 2, OFFSET pagination can still duplicate or skip items. Deterministic sort keys stabilize ordering, not concurrent mutations. For rapidly changing datasets, **keyset pagination** or suitable snapshot/transaction isolation may be preferable.

### 14.3. Do Not Arbitrarily Combine Collection FETCH JOIN with DTOs

A query like:

~~~jpql
select new com.example.catalog.dto.ProductSimpleRow(
    p.id, p.name
)
from Product p
join fetch p.tags
~~~

is not a portable way to load a collection into a DTO. **FETCH JOIN** controls association loading for selected owning entities; when projecting solely `SELECT NEW DTO` without selecting the owning entity as an entity result, providers may fail or exhibit unexpected semantics.

If the DTO needs scalar values from Tag, use a **regular JOIN** and select the needed fields. If you need the full tag list per Product, use flat rows or the two-query grouping pattern from Section 13, or another deliberate query strategy.

## 15. DTOs and the Persistence Context: What Is Managed?

Consider:

~~~java
List<ProductRow> rows = em.createQuery(
    "select new com.example.catalog.dto.ProductRow(" +
    "p.id, p.sku, p.name, c.name, p.price) " +
    "from Product p left join p.category c",
    ProductRow.class
).getResultList();
~~~

Each `ProductRow` is instantiated via its constructor. **The DTO itself is not a managed entity**, does not participate in dirty checking, and is not automatically flushed to the database even if fields on a mutable DTO class are modified.

### 15.1. You Cannot Call em.remove(dto) Like an Entity

~~~java
ProductRow row = rows.get(0);
// em.remove(row);  // Invalid: ProductRow is not a JPA entity.
~~~

To delete the Product:

~~~java
Product managed = em.find(Product.class, row.id());
if (managed != null) {
    em.remove(managed);
}
~~~

Real business workflows must also verify authorization, deletion rules, and FK constraints within a transaction. Use the DTO's ID to **identify** the entity to modify, not as a managed object itself.

### 15.2. SELECT NEW Can Still Receive an Entity Argument

JPA permits constructor expressions containing an **identification variable** or path evaluating to an entity in valid cases:

~~~java
public record ProductWithCategory(
    Long id,
    Category category
) {}
~~~

~~~jpql
select new com.example.catalog.dto.ProductWithCategory(
    p.id, c
)
from Product p join p.category c
~~~

In that case, **the outer DTO is unmanaged**, yet **the passed Category** can still be a managed entity bound to the persistence context. As a result:

- The query may force the provider to materialize full `Category` entities.
- The DTO holds an entity reference that can trigger lazy associations during JSON serialization.
- Mutating that managed `Category` via the reference can trigger dirty checking.
- The "load scalars only without entity overhead" benefit can be lost.

If your goal is a lightweight API response, pass **c.id, c.name** into a `CategorySummary` DTO instead of embedding a `Category` entity inside the DTO.

### 15.3. DTOs Do Not Inherit Entity Caching Automatically

Entity results integrate with the identity map/persistence context, first-level cache, and provider second-level cache. DTO constructor expressions **do not become primary-key-cached managed entities**.

If you run the same DTO query repeatedly, the provider may execute SQL every time unless query caching or an application cache layer is configured. Never assume "using a DTO means Hibernate caches everything automatically".

Conversely, DTOs avoid full dirty-checking overhead for materialized entities, offering an advantage when reading large lists. Balance query cost, materialization, and caching based on actual workload.

## 16. DTOs, N+1, and LazyInitializationException

A common source of N+1 queries:

~~~java
List<Product> products = em.createQuery(
    "select p from Product p",
    Product.class
).getResultList();

List<ProductRow> rows = products.stream()
    .map(p -> new ProductRow(
        p.getId(),
        p.getSku(),
        p.getName(),
        p.getCategory() == null
            ? null
            : p.getCategory().getName(),
        p.getPrice()
    ))
    .toList();
~~~

With **`@ManyToOne(fetch=LAZY)`**, reading **`category.getName()`** can trigger extra `SELECT` statements for unloaded Categories. Inside a transaction this causes extra round-trips; outside a transaction it can throw `LazyInitializationException` on providers like Hibernate.

A constructor DTO query using:

~~~jpql
select new com.example.catalog.dto.ProductRow(
    p.id, p.sku, p.name, c.name, p.price
)
from Product p left join p.category c
~~~

gives the provider everything needed to fetch **c.name** directly via the SQL `JOIN`. The service never traverses `Product.category` in Java to build the DTO. This is a classic benefit of query projections.

### 16.1. DTO Queries Do Not Guarantee a Single SQL Statement in All Cases

If a DTO query invokes vendor functions, passes entity references, or application code fetches extra associations in a post-query loop, additional SQL statements can still execute. Inspect real SQL logs/tracing. `SELECT NEW` alone is not a blanket guarantee against N+1 across every workflow.

### 16.2. When an API Needs Multi-Level Data

For example, `ProductRow` needs:

~~~text
product
  category.name
  supplier.address.city
~~~

JPQL can JOIN across multiple single-valued associations and select scalars:

~~~jpql
select new com.example.catalog.dto.ProductDetailRow(
    p.id,
    p.name,
    c.name,
    city.name
)
from Product p
left join p.category c
left join p.supplier s
left join s.address a
left join a.city city
~~~

This example assumes **Product.supplier**, **Supplier.address**, and **Address.city** are appropriately mapped attributes. If `Address` is an embeddable or non-entity component, path navigation differs and JOIN is not always valid. Check mappings before joining.

A single query with many JOINs is not automatically faster than multiple small queries: data volume and cardinality govern cost. However, scalar projections prevent serializers from traversing an entire object graph when producing API output.

## 17. Performance: Where DTOs Help and Where They Do Not

### 17.1. Costs That Can Be Saved

When only a few columns are needed, DTO constructors can reduce:

- Bytes transferred over JDBC and the network by selecting fewer columns.
- Full entity materialization and identity resolution cost.
- Persistence context memory footprint for paginated lists.
- Dirty checking overhead on entities that are never instantiated.
- Accidental lazy loading triggered while mapping entities to DTOs without a matching fetch plan.

In particular, read-only reporting screens over many rows typically benefit more from projections than loading entities only to discard most fields.

### 17.2. Costs DTOs Do Not Eliminate Automatically

- Large table scans due to missing indexes.
- Row multiplication from to-many JOINs.
- Sorting or aggregating huge datasets.
- Deep `OFFSET` pagination.
- CPU-heavy SQL expressions.
- Loading 1 million DTOs into a single `List` at once.
- Cache misses, connection contention, or lock/isolation waits.

Do not compare a 5-column DTO query against an entity query with 3 collection `FETCH JOIN`s and conclude **constructor expressions are inherently faster than every entity query**. Compare queries serving the same use case with the same required data.

### 17.3. When Entity Results Are Better Suited

If the business flow requires:

- Updating entities with transactions and dirty checking.
- Aggregate cascade/orphan removal.
- Executing domain behavior on managed entities.
- Reusing entities already loaded in the persistence context.

then **loading entities** is a better choice than returning DTOs and trying to patch updates backward. DTOs serve **read models and transport**, not a wholesale replacement for entities in persistence.

### 17.4. Indexes and Predicates Matter More Than the new Syntax

~~~jpql
where p.status = :status
and p.price between :min and :max
order by p.price, p.id
~~~

On the database, indexes tailored to `status`, `price`, and `id` may be needed depending on data distribution. A DTO projection will not avoid full table scans if predicates cannot use indexes on a large table. Always examine generated SQL and **`EXPLAIN`/`EXPLAIN ANALYZE`** on the real DBMS.

### 17.5. Transaction Management for DTO Queries

Read-only DTOs are typically queried within a **read-only transaction** or valid `EntityManager` scope. Once constructed, scalar DTOs can be used outside transactions without depending on lazy entity proxies, provided they hold no entity references or lazy objects inside.

However, if an API requires **two queries** (header and lines), choose an appropriate transaction/snapshot isolation level to keep results consistent. A read-only transaction hint is a framework/runtime setting, **not automatically strict snapshot isolation across every DBMS**.

## 18. Differences to Know vs. Native SQL

**`SELECT NEW` is JPQL syntax**, not standard SQL syntax:

~~~jpql
select new com.example.catalog.dto.ProductRow(
    p.id, p.sku, p.name, c.name, p.price
)
from Product p left join p.category c
~~~

Do not pass this verbatim to **`createNativeQuery()`** or run it in a database SQL console. SQL engines do not understand **`new com.example...`** or Java property paths like `p.category`.

### 18.1. createNativeQuery() Requires Its Own Mapping

Native SQL:

~~~sql
SELECT
    p.id,
    p.sku,
    p.name,
    c.name AS category_name,
    p.price
FROM products p
LEFT JOIN categories c ON c.id = p.category_id
~~~

If you call:

~~~java
List<?> rows = em.createNativeQuery(sql).getResultList();
~~~

the default result for multi-column queries is usually arrays of SQL/Java values per provider/JDBC. It **does not automatically detect** `ProductRow` just because the DTO class exists.

### 18.2. @SqlResultSetMapping and @ConstructorResult

JPA provides constructor mapping for **native SQL result sets**:

~~~java
@SqlResultSetMapping(
    name = "ProductRowMapping",
    classes = @ConstructorResult(
        targetClass = com.example.catalog.dto.ProductRow.class,
        columns = {
            @ColumnResult(name = "id", type = Long.class),
            @ColumnResult(name = "sku", type = String.class),
            @ColumnResult(name = "name", type = String.class),
            @ColumnResult(name = "category_name", type = String.class),
            @ColumnResult(name = "price", type = BigDecimal.class)
        }
    )
)
@Entity
public class Product {
    // Mapped fields as shown earlier.
}
~~~

These annotations come from **jakarta.persistence**, and **BigDecimal** comes from `java.math`. This snippet only illustrates adding result-set mapping annotations to an existing entity; do not create a duplicate `Product` entity with the same name in your application.

When executing:

~~~java
@SuppressWarnings("unchecked")
List<ProductRow> rows = em.createNativeQuery(
    """
    select p.id as id,
           p.sku as sku,
           p.name as name,
           c.name as category_name,
           p.price as price
    from products p
    left join categories c on c.id = p.category_id
    """,
    "ProductRowMapping"
).getResultList();
~~~

`@ConstructorResult` instructs the provider to instantiate the DTO from column aliases in the declared order.

### 18.3. Key Differences Between the Two Techniques

| Feature | JPQL `SELECT NEW` | Native `@ConstructorResult` |
|---|---|---|
| Query language | JPQL entity/attribute paths | DBMS SQL |
| DTO instantiation syntax | `new FullyQualifiedDto(...)` in SELECT | `@SqlResultSetMapping` + `@ConstructorResult` |
| Table/column names | Entity and property names | SQL table/column names |
| Column aliases | Not required per constructor argument | Must match `@ColumnResult` |
| Portability | Relatively high with standard JPQL | SQL and DB functions can be vendor-specific |
| Complex CTEs/window queries | Depends on JPQL version/provider support | Usually more flexible per DBMS |
| Common mapping errors | Constructor/type mismatch | Wrong alias, JDBC type, or column order |

**Do not conflate `SELECT NEW` with `@SqlResultSetMapping`.** Both can construct DTOs, yet they belong to two different query APIs.

## 19. Criteria API and Constructor Projections

When queries have dynamic filters, the Criteria API can construct a constructor expression without concatenating JPQL fragments:

~~~java
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ProductRow> cq = cb.createQuery(ProductRow.class);

Root<Product> product = cq.from(Product.class);
Join<Product, Category> category = product.join(
    "category", JoinType.LEFT
);

cq.select(cb.construct(
    ProductRow.class,
    product.get("id"),
    product.get("sku"),
    product.get("name"),
    category.get("name"),
    product.get("price")
));

cq.where(cb.equal(
    product.get("status"), ProductStatus.ACTIVE
));

cq.orderBy(
    cb.asc(product.get("name")),
    cb.asc(product.get("id"))
);

TypedQuery<ProductRow> query = em.createQuery(cq);
List<ProductRow> rows = query.getResultList();
~~~

**`cb.construct(ProductRow.class, ...)`** is the Criteria equivalent of JPQL `SELECT NEW`, accepting Criteria **`Selection<?>`** arguments. String property names shown here can be replaced with the static metamodel (`Product_`, `Category_`) if generated in your project for compile-time refactoring safety.

### 19.1. When Does Criteria API Make Sense?

- Filters have many optional branches combined dynamically.
- Predicates need to be reused across queries.
- Static metamodel helps prevent property typos.
- Queries must be assembled programmatically instead of string concatenation.

For static, readable queries, **JPQL `SELECT NEW` is usually shorter**. There is no requirement to convert every constructor expression to Criteria just to avoid a few literals.

### 19.2. Constructor Mismatches Can Still Happen

The Criteria API does not magically fix DTO signatures. If **`cb.construct()`** passes the wrong number, order, or `Selection` types, the provider can still raise errors when building or running the query. The static metamodel validates property path types, yet **does not replace ensuring constructor compatibility**.

## 20. Spring Data JPA and DTO Projections

In Spring Data JPA applications, repository queries can be declared with `@Query`:

~~~java
package com.example.catalog.repository;

import com.example.catalog.dto.ProductRow;
import com.example.catalog.model.ProductStatus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.List;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Query("""
        select new com.example.catalog.dto.ProductRow(
            p.id,
            p.sku,
            p.name,
            c.name,
            p.price
        )
        from Product p
        left join p.category c
        where p.status = :status
        order by p.name, p.id
        """)
    List<ProductRow> findRows(
        @Param("status") ProductStatus status
    );
}
~~~

Spring Data JPA also provides other projection mechanisms such as **interface-based projections**, convention-based class projections, and dynamic projections. Still, **when writing explicit JPQL `SELECT NEW`**, DTO creation follows JPA's standard constructor expression mechanism.

### 20.1. Interface Projections Are Not SELECT NEW

An interface:

~~~java
public interface ProductNameView {
    Long getId();
    String getName();
}
~~~

is mapped by Spring Data using its own proxy/projection machinery. It is **not** a class whose constructor JPA invokes via `SELECT NEW`.

### 20.2. Repository Pageable and Count Queries

With Spring Data:

~~~java
@Query(
    value = """
        select new com.example.catalog.dto.ProductRow(
            p.id, p.sku, p.name, c.name, p.price
        )
        from Product p left join p.category c
        where p.status = :status
        """,
    countQuery = """
        select count(p) from Product p
        where p.status = :status
        """
)
Page<ProductRow> findPage(
    @Param("status") ProductStatus status,
    Pageable pageable
);
~~~

This snippet assumes imports for **org.springframework.data.domain.Page**, **Pageable**, and the corresponding repository/model classes. If the data query uses a to-many JOIN filter, **countQuery** must reflect the true root count, potentially requiring `DISTINCT` or `EXISTS`. An inaccurate count query corrupts `totalElements` and `totalPages` even when DTO rows are accurate.

### 20.3. Do Not Rely Arbitrarily on Framework Query Rewriting

Some Spring Data versions can rewrite query forms into DTO projections based on return type. That is a framework feature, not standard required JPQL syntax. If you want full clarity over SQL and constructor invocation, write explicit **`SELECT NEW`** backed by integration tests. Always verify support for your exact Spring Data and JPA provider versions.

## 21. Common Errors and How to Diagnose Them

### 21.1. Unable to Resolve a Matching Constructor

Provider messages often look like:

~~~text
Could not resolve constructor for class ...
Missing constructor for type ...
Cannot instantiate class ...
~~~

Causes:

1. Wrong number of arguments.
2. Wrong argument order.
3. Wrong Java types (`Long` vs. `Integer`, `BigDecimal` vs. `Double`, enum vs. `String`).
4. Missing `public` visibility on the constructor or inaccessible DTO class.
5. DTO changed without updating the JPQL string.
6. Null passed into a primitive parameter.

Example:

~~~java
public record ProductCount(String name, Integer count) {}
~~~

with query:

~~~jpql
select new com.example.catalog.dto.ProductCount(
    p.name, count(p)
)
from Product p
group by p.name
~~~

**`COUNT` returns `Long`**, so change the component to **`Long count`**.

### 21.2. DTO Class Not Found

~~~jpql
select new ProductRow(p.id, p.name) from Product p
~~~

If the provider reports it cannot locate `ProductRow`, use the **fully qualified name**:

~~~jpql
select new com.example.catalog.dto.ProductSimpleRow(
    p.id, p.name
)
from Product p
~~~

Also ensure the class is on the runtime classpath/module path in the right package. If you rename a Java package and forget to update the JPQL literal, the query breaks.

### 21.3. Wrong Property Name

~~~jpql
select new com.example.catalog.dto.ProductSimpleRow(
    p.product_id, p.product_name
)
from Product p
~~~

If the entity defines only **id** and **name**, this fails because SQL column names were used. Use **`p.id, p.name`** in JPQL. `@Column(name="...")` does not rename the Java property.

### 21.4. Referencing c.name Without Declaring Alias c

~~~jpql
select new com.example.catalog.dto.ProductRow(
    p.id, p.sku, p.name, c.name, p.price
)
from Product p
~~~

Alias **c** is undeclared. Add:

~~~jpql
left join p.category c
~~~

to the query's `FROM`/`JOIN` clause so the alias is in scope.

### 21.5. Missing Rows Due to INNER JOIN

A Product has `category = null`, yet the query uses:

~~~jpql
from Product p join p.category c
~~~

That Product is filtered out. To keep uncategorized Products, use **left join** and handle null **c.name** or apply `COALESCE`.

### 21.6. Duplicate DTOs from To-Many JOINs

Selecting Product ID/name while joining `tags` yields multiple rows. When only filtering by Tag, use `EXISTS` or appropriate `SELECT DISTINCT`; when multiple Tags are needed in the response, project flat rows and group in Java or run two queries.

### 21.7. Aggregate Without GROUP BY

~~~jpql
select new com.example.catalog.dto.CategoryProductCount(
    c.id, c.name, count(p)
)
from Category c join c.products p
~~~

lacks `GROUP BY` alongside non-aggregated columns and will fail query/SQL validation. Add **group by c.id, c.name** to produce one row per Category.

### 21.8. Inflated Totals from Multiple To-Many JOINs

Joining `lines` and `discounts`/`coupons` simultaneously multiplies rows. **`sum(distinct amount)`** cannot fix totals when multiple valid lines legitimately share identical amounts. Change the query shape or pre-aggregate each association separately.

### 21.9. DTO Has a List, Yet Provider Does Not Group Children

A JPQL constructor creates **one DTO per projection row**, not a nested `List<OrderLineDTO>` when one Order has many lines. Use the two-query approach or flat rows + grouping to construct collections intentionally.

### 21.10. Fetch Join Does Not Fit SELECT NEW

Do not add **join fetch** hoping to avoid N+1 inside a constructor query selecting scalar DTOs. Fetch joins belong to entity queries loading an owning entity; DTO queries should use regular JOINs and project the needed fields.

### 21.11. DTO Holds an Entity and Triggers LazyInitializationException

If a DTO takes the whole **Category** entity and API serialization calls getters on `Category` after the transaction closes, lazy associations can still fail. To keep DTOs detached from the persistence context, pass **scalars** or pure value child DTOs rather than entities.

### 21.12. Mutating a DTO Does Not Persist Changes

DTOs are not managed entities. Modifying fields on a mutable DTO is ignored by JPA dirty checking. To update the DB, load the managed entity and call domain methods or run controlled DML.

### 21.13. Changing a Constructor Breaks Existing Queries

Adding a **currency** component to a record alters its canonical constructor. Existing `SELECT NEW` queries passing 5 arguments stop matching unless a supported overload exists. When modifying shared DTOs, update calling queries or introduce a new use-case DTO.

### 21.14. Aliases Inside Constructor Expressions

Do not write:

~~~jpql
select new com.example.catalog.dto.ProductSimpleRow(
    p.id as id,
    p.name as name
)
from Product p
~~~

assuming standard JPQL constructor expressions accept aliases after each argument. Constructors bind arguments by position; aliases inside the argument list are not portable JPQL syntax. Write:

~~~jpql
select new com.example.catalog.dto.ProductSimpleRow(
    p.id, p.name
)
from Product p
~~~

If alias-based lookup is needed, use **Tuple** outside a constructor instead of attaching aliases inside constructor arguments.

### 21.15. Numeric Type Mismatch from DB Aggregations

If `quantity` is `Integer` and `SUM(quantity)` returns `Long`, a record parameter **`Integer totalQuantity`** will not match. If `price` is `BigDecimal` while `AVG(price)` returns `Double`, **`BigDecimal averagePrice`** may fail to match. Always inspect the **return type of the JPQL expression**, not just the underlying column type.

### 21.16. Using SELECT NEW in Native SQL

The syntax **`new com.example.Dto(...)`** belongs to JPQL/HQL, not database SQL. Use JPQL `createQuery()` or native `@SqlResultSetMapping`/`@ConstructorResult`—never mix the two APIs.

### 21.17. Wrong Count Query Behind Paged DTOs

An API returns `Page<ProductRow>`, yet the count query counts Tag JOIN rows instead of Products. Page contents may look fine while **`totalElements`** is inflated. Decide whether pagination counts Products, Tags, or relation rows and write the count query to match.

## 22. Testing Projections Against the Data Contract

Integration tests using JUnit 5 in a configured JPA environment should verify **both the shape and values** of DTOs, not merely that "no exception was thrown".

### 22.1. Testing a Product with a Category

Assuming fixture data with a known Product ID, Category, and price:

~~~java
@Test
void productRowContainsExpectedFields() {
    ProductRow row = em.createQuery(
        "select new com.example.catalog.dto.ProductRow(" +
        "p.id, p.sku, p.name, c.name, p.price) " +
        "from Product p left join p.category c " +
        "where p.sku = :sku",
        ProductRow.class
    ).setParameter("sku", "KB-001")
     .getSingleResult();

    assertEquals("KB-001", row.sku());
    assertEquals("Mechanical Keyboard", row.name());
    assertEquals("Accessories", row.categoryName());
    assertEquals(0, new BigDecimal("890000.00")
        .compareTo(row.price()));
}
~~~

The test assumes JUnit Assertions, **`BigDecimal`**, and **`ProductRow`** imports, with fixtures prepared inside the schema/test transaction. Compare `BigDecimal` using `compareTo()` when checking numeric equality, since `equals()` also compares scale.

### 22.2. Testing Null from LEFT JOIN

Insert a Product without a Category:

~~~java
ProductRow row = em.createQuery(
    "select new com.example.catalog.dto.ProductRow(" +
    "p.id, p.sku, p.name, c.name, p.price) " +
    "from Product p left join p.category c " +
    "where p.sku = :sku",
    ProductRow.class
).setParameter("sku", "UNCATEGORIZED")
 .getSingleResult();

assertNull(row.categoryName());
~~~

If the query uses `COALESCE` in `SELECT`, assert the default fallback string instead of null.

### 22.3. Testing Aggregates and Empty Categories

Prepare a Category with no Products. Execute:

~~~jpql
select new com.example.catalog.dto.CategoryProductCount(
    c.id, c.name, count(p)
)
from Category c left join c.products p
group by c.id, c.name
~~~

The empty Category must return **`productCount = 0L`**. If `INNER JOIN` were used by mistake, the empty Category would have no row at all; tests should catch this when requirements expect all categories.

### 22.4. Testing That DTOs Are Unmanaged

~~~java
ProductRow row = em.createQuery(
    "select new com.example.catalog.dto.ProductRow(" +
    "p.id, p.sku, p.name, c.name, p.price) " +
    "from Product p left join p.category c",
    ProductRow.class
).setMaxResults(1)
 .getSingleResult();

assertFalse(
    ProductRow.class.isAnnotationPresent(jakarta.persistence.Entity.class)
);
~~~

Because `ProductRow` is not `@Entity`, **`EntityManager.contains(row)`** may throw **`IllegalArgumentException`** for non-entity objects instead of returning `false`. Therefore, this test checks that the DTO class **is not annotated with `@Entity`**; avoid relying on `contains(nonEntity)` as an assertion for unmanaged status.

If you need to verify practically that editing a DTO does not write to the DB, mutate a mutable DTO via setter, commit, and reload `Product` in a fresh `EntityManager` to confirm `Product` is unchanged. With records, immutability prevents direct component mutation altogether.

### 22.5. Testing Pagination and Stable Ordering

Insert multiple Products sharing the same price with different IDs:

~~~java
List<ProductRow> page = em.createQuery(
    "select new com.example.catalog.dto.ProductRow(" +
    "p.id, p.sku, p.name, c.name, p.price) " +
    "from Product p left join p.category c " +
    "order by p.price asc, p.id asc",
    ProductRow.class
).setFirstResult(10)
 .setMaxResults(10)
 .getResultList();
~~~

Verify maximum page size and `price`/`id` ordering. With enough fixture rows, tests can confirm IDs never duplicate across pages when there are no concurrent writes.

### 22.6. Testing on a Production-Like DBMS/Provider

H2 or another in-memory DB may not mirror production DBMS type conversions, collations, JOIN behavior, precision/scale, or constructor resolution errors accurately. For complex aggregates or native functions, test against the real DBMS/dialect/provider or suitable test containers.

**Do not benchmark performance from JUnit tests containing a handful of fixture rows.** Verifying DTO contracts and measuring query plans/latency are separate concerns.

## 23. Design Use-Case DTOs Instead of One DTO for Every Screen

A common anti-pattern is creating one **ProductDTO** with dozens of fields and reusing it for lists, details, search results, and report exports:

~~~text
ProductDTO
  id, sku, name, price, categoryName, supplierName,
  stock, warehouse, tags, reviews, createdAt, updatedAt, ...
~~~

When each query needs only a subset of fields, teams end up adding near-duplicate constructors, passing nulls everywhere, or fetching extra columns just to satisfy a shared constructor.

Instead, split DTOs by purpose:

~~~java
public record ProductListRow(
    Long id,
    String sku,
    String name,
    BigDecimal price
) {}

public record ProductSearchHit(
    Long id,
    String name,
    String categoryName
) {}

public record ProductPriceStats(
    String categoryName,
    Long count,
    BigDecimal totalPrice
) {}
~~~

Each DTO has:

- **A name reflecting its contents** and presentation purpose.
- **A clear constructor** with a manageable argument count.
- **Accurate types** for nullable values and aggregates.
- **Controlled parameter ordering**.
- **No managed entities** when a pure read model is desired.

More DTOs mean maintaining more query definitions, in exchange for avoiding a "god DTO" that couples screens together. There is no need to split DTOs for every single query when multiple use cases genuinely share one stable contract.

### 23.1. DTO Nullability Rules

When a field can be null due to `LEFT JOIN` or aggregation, decide explicitly:

1. Does the API permit null?
2. Should `COALESCE` provide a fallback value?
3. Should the field be omitted from the DTO?
4. Should an additional status indicate "no data yet"?

Do not mask a missing Category with an empty string if clients distinguish **uncategorized** from **empty category name**. Likewise, never use `0` to stand in for "no statistical data" when business logic differentiates them.

### 23.2. Security Requirements Are Not Automatically Handled by SELECT NEW

Selecting only a few columns in a DTO reduces accidental data exposure, yet **does not enforce authorization by itself**:

~~~jpql
select new com.example.orders.dto.OrderHeaderRow(
    o.id, o.orderNumber
)
from PurchaseOrder o
where o.tenant.id = :tenantId
~~~

In multi-tenant applications, constrain queries by tenant or user permissions per policy. Never let clients supply another tenant's `tenantId` unchecked. Even a minimal constructor projection leaks data if the **`WHERE` predicate** omits authorization filters.

### 23.3. Entity Projections for Writes and DTO Projections for Reads

A practical codebase pattern:

~~~text
GET /products:
  SELECT NEW ProductListRow(...)
  -> JSON read model

POST /products/{id}/rename:
  em.find(Product.class, id)
  -> authorize, validate, product.rename(...)
  -> transaction commit
~~~

This keeps DTOs separate from entity mutation and leaves the service in charge of writes. Not every app needs full CQRS, yet **separating read projections from write models** helps even in straightforward CRUD services.

## 24. Step-by-Step Workflow for Writing a New Constructor Expression

When handed a new list or reporting requirement, follow these steps:

1. **Define what one result row represents:** a Product, an Order, a Category, or an aggregate group?
2. **List the exact fields needed:** ID, name, joined attributes, counts, and sums.
3. **Determine the Java type of each expression:** check entity mappings and `COUNT`/`SUM`/`AVG` rules.
4. **Determine nullability:** especially for `LEFT JOIN`s, empty aggregate groups, and `CASE`/`COALESCE`.
5. **Write the DTO first:** an immutable record or class with parameters in exact order.
6. **Write `SELECT NEW` with the full package name:** pass the expressions matching the constructor.
7. **Add JOINs deliberately:** understand inner vs. left joins and avoid unnecessary to-many JOINs.
8. **Check row multiplicity:** can an entity repeat due to a JOIN, and do you need `EXISTS`/`DISTINCT`/`GROUP BY`?
9. **Add `WHERE` and `ORDER BY`:** use bound parameters and deterministic sort keys.
10. **If paginating:** write a matching count query with the same filters and right counting unit.
11. **If nested DTO collections are required:** pick two queries or flat rows + grouping—do not expect constructors to aggregate lists automatically.
12. **Run tests and inspect SQL:** verify outputs, nulls, types, and query plans on the real provider.

### 24.1. Walkthrough from Requirement to DTO

Requirement: "Display active products with their category name if present, and price, sorted by name."

**Step A — DTO:**

~~~java
package com.example.catalog.dto;

import java.math.BigDecimal;

public record ProductListRow(
    Long id,
    String name,
    String categoryName,
    BigDecimal price
) {}
~~~

**Step B — Query:**

~~~jpql
select new com.example.catalog.dto.ProductListRow(
    p.id,
    p.name,
    c.name,
    p.price
)
from Product p
left join p.category c
where p.status = :active
order by p.name asc, p.id asc
~~~

**Step C — Execution:**

~~~java
List<ProductListRow> rows = em.createQuery(
    jpql, ProductListRow.class
).setParameter("active", ProductStatus.ACTIVE)
 .setMaxResults(50)
 .getResultList();
~~~

**Step D — Interpretation:** one row corresponds to one Product because joining `category` is many-to-one. Category can be null while the Product still appears thanks to `LEFT JOIN`. The constructor receives exact **`Long, String, String, BigDecimal`** arguments.

This is a clean DTO projection use case: concise, free of entity references, no nested collections needed, loading strictly screen-specific data.

## 25. Hands-On Exercises

### Exercise 1: Converting Object[] to a Constructor Expression

Given:

~~~java
List<Object[]> rows = em.createQuery(
    "select p.id, p.name, p.price from Product p",
    Object[].class
).getResultList();
~~~

Define DTO **`ProductBrief(Long id, String name, BigDecimal price)`** and rewrite the JPQL to return `List<ProductBrief>`.

**Hint:**

~~~java
public record ProductBrief(Long id, String name, BigDecimal price) {}
~~~

~~~jpql
select new com.example.catalog.dto.ProductBrief(
    p.id, p.name, p.price
)
from Product p
~~~

When executing, pass **`ProductBrief.class`** to `EntityManager.createQuery()` to obtain a `TypedQuery`.

### Exercise 2: Wrong Constructor Order and Types

DTO:

~~~java
public record ProductRow2(
    Long id,
    String name,
    BigDecimal price
) {}
~~~

Query:

~~~jpql
select new com.example.catalog.dto.ProductRow2(
    p.name, p.price, p.id
)
from Product p
~~~

**Question:** Does the query match the constructor?

**Answer:** No. The constructor expects `Long, String, BigDecimal`, whereas the query passes `String, BigDecimal, Long`. Reorder the arguments to **`p.id, p.name, p.price`**.

### Exercise 3: Optional Category

`Product.category` allows nulls. Current query:

~~~jpql
select new com.example.catalog.dto.ProductSearchHit(
    p.id, p.name, c.name
)
from Product p join p.category c
~~~

**Requirement:** keep uncategorized Products as well.

**Hint:** Switch to **`left join p.category c`**. Leave `categoryName` null, or use **`coalesce(c.name, 'Uncategorized')`** if required by the API contract.

### Exercise 4: COUNT with a DTO

Declared DTO:

~~~java
public record StatusCount(ProductStatus status, int count) {}
~~~

Query:

~~~jpql
select new com.example.catalog.dto.StatusCount(
    p.status, count(p)
)
from Product p
group by p.status
~~~

**Question:** Is there an issue with the DTO signature?

**Answer:** `COUNT` returns **`Long`**, so use **`Long count`**, not `int`. If `int` is needed later, convert carefully after projection with overflow checks.

### Exercise 5: Categories Without Products

A Category has no Products yet. The report must still return that Category with `productCount = 0`.

**Requirement:** choose `INNER JOIN` or `LEFT JOIN`? Use `count(c)` or `count(p)`?

**Answer:** **`LEFT JOIN`** to retain empty Categories; **`count(p)`** so groups without Products yield `0`.

### Exercise 6: Order Total Amount

Given `PurchaseOrder.lines` and `OrderLine.lineAmount`: `BigDecimal`.

**Requirement:** build `OrderAmountRow(Long orderId, BigDecimal amount)`, including orders with zero lines as `amount = 0`.

**Hint:**

~~~jpql
select new com.example.orders.dto.OrderAmountRow(
    o.id,
    coalesce(sum(l.lineAmount), :zero)
)
from PurchaseOrder o
left join o.lines l
group by o.id
~~~

Bind **`:zero = BigDecimal.ZERO`** and confirm the DTO parameter is `BigDecimal`.

### Exercise 7: Tag JOIN Producing Duplicate DTOs

A Product has three Tags all matching the search. The `ProductSimpleRow` query joins `p.tags` and returns three rows with the same `productId`.

**Question:** How should this be fixed if only one row per Product is desired?

**Hint:** Use **`SELECT DISTINCT NEW`** if projection values match, or **`WHERE EXISTS`** to filter Products without multiplying outer SELECT rows. Do not rely on collecting into a `HashSet` of DTOs and treat that as SQL optimization.

### Exercise 8: Multiple JOINs Corrupting SUM

An Order has 3 lines and 2 coupons. A query joins both and runs `SUM(lineAmount)`, seeing the total double.

**Question:** Is `sum(distinct lineAmount)` reliably correct?

**Answer:** No. Two distinct lines legitimately having identical `lineAmount` would be collapsed by `DISTINCT`, corrupting the sum. Split the aggregations, redesign with appropriate queries/CTEs, or compute the two sets independently before combining.

### Exercise 9: Nested DTOs

You want:

~~~java
public record OrderDetail(
    Long id,
    List<OrderLineRow> lines
) {}
~~~

**Question:** Will a single JPQL `SELECT NEW` joining `o.lines` populate `List<OrderLineRow>` automatically?

**Answer:** Not via standard JPQL constructor expressions. It instantiates one DTO per projection row. Use two queries or flat DTO rows grouped by `orderId`.

### Exercise 10: Paginating by Order

A query joining `Order` with `lines` returns 1,000 rows, yet you want 20 Orders per page. If you call `setMaxResults(20)` on the flat query, do you reliably get 20 Orders?

**Answer:** Not guaranteed. An Order with multiple lines occupies multiple JOIN rows. Paginate the 20 Order IDs/headers first, then fetch lines for those Orders in another query.

### Exercise 11: Unmanaged DTOs

A mutable `ProductRow` has `setPrice()`. A developer calls `setPrice(100)` and commits the transaction expecting `products.price` to update.

**Question:** Does dirty checking happen?

**Answer:** Not on the DTO itself—it is not a managed entity. To update data, load the managed `Product` by ID and invoke domain methods inside a transaction.

### Exercise 12: Native SQL

Query written as:

~~~sql
SELECT new com.example.catalog.dto.ProductBrief(
    p.id, p.name, p.price
)
FROM products p
~~~

**Question:** Can this run via `createNativeQuery()`?

**Answer:** No. `SELECT NEW` is JPQL, not SQL syntax. Use **`createQuery()`** with entity and Java property names, or use native SQL plus `@SqlResultSetMapping`/`@ConstructorResult` when DB-specific SQL is needed.

### Exercise 13: DTO Holding a Category Entity

~~~java
public record ProductWithCategory(Long id, Category category) {}
~~~

**Question:** Is `ProductWithCategory` completely independent of the persistence context?

**Hint:** The outer DTO is unmanaged, yet the inner `Category` reference can be a managed entity still carrying lazy associations. If a context-independent response is required, project scalar `categoryId`/`categoryName` or a child DTO instead.

### Exercise 14: CASE WHEN

An application needs price tiers **`PREMIUM`**, **`STANDARD`**, **`BUDGET`** based on `price`.

**Requirement:** return `ProductPriceLabel(Long id, String name, String priceLevel)` from one query.

**Hint:** Use **`CASE WHEN`** inside `SELECT NEW` with three `String` branches, passing thresholds as bound parameters rather than hardcoding amounts in Java strings.

### Exercise 15: Null Passed to a Primitive

DTO:

~~~java
public record ProductCategoryInfo(Long id, long categoryId) {}
~~~

A `LEFT JOIN Category` query can yield null `c.id`.

**Question:** How to fix?

**Answer:** Use **`Long categoryId`** when null is valid. Never try to bind null into primitive `long`.

### Exercise 16: Spring Data Projections

A repository uses **`@Query`** returning **`Page<ProductRow>`**. The data query joins `p.tags` to filter by `tagName`, while the count query uses **`count(p)`** with the same JOIN.

**Question:** Why can `totalElements` be inflated?

**Hint:** A to-many JOIN can count the same Product multiple times. Clarify the pagination unit and consider **`count(distinct p.id)`** or `EXISTS` in the count query matching filter semantics.

### Exercise 17: Customer Data and Access Control

A DTO projects only `orderId` and `orderNumber`, yet the JPQL omits tenant/user filtering and returns orders across all customers.

**Question:** Does the DTO protect access control automatically?

**Answer:** No. Constructor expressions do not replace authorization. Queries must enforce valid access predicates, tenant isolation, and permitted fields.

## 26. Quick Reference Table

| Need | Approach |
|---|---|
| Only a few fields from one entity | `SELECT NEW` scalar DTO |
| Optional many-to-one attributes | `LEFT JOIN`, handle null |
| Require entities to have an association | `INNER JOIN` or `WHERE EXISTS` |
| Counts per group | `SELECT NEW` with `COUNT`, `GROUP BY`, `Long` |
| Total monetary amount | `SUM` on `BigDecimal`, check nulls and JOIN cardinality |
| Average value | `AVG` returns `Double` under JPQL semantics |
| Conditional display classification | `CASE WHEN` inside constructor expression |
| Default string fallback | `COALESCE` when matching API contract |
| To-many JOIN duplicates DTOs | `DISTINCT`/`EXISTS` or restructure query |
| Nested child `List` in DTO | Two queries or flat rows then grouping |
| Paginate parents with children | Paginate parent IDs/headers first, batch-fetch children |
| Update database state | Load managed entity instead of mutating DTO |
| DB-specific SQL | Native SQL with `ConstructorResult` or matching mapping |
| Many dynamic filters | Criteria API with `cb.construct` or safe dynamic JPQL |
| Using Spring Data JPA | `@Query SELECT NEW` or appropriate framework projection |
| DTO constructor errors | Check FQCN, argument count, order, types, nullability |
| Slow query | Inspect SQL/`EXPLAIN`, cardinality, indexes, sort, pagination |
| Per-user data safety | Add authorization/tenant predicates |

## 27. Summary

**JPQL constructor expressions** allow writing **`SELECT NEW package.name.DTO(...)`** so the JPA provider instantiates result objects via their constructor from the projected expressions. This is a direct, explicit, and practical technique for **read models, list screens, reports, and REST APIs** when loading full managed entities is unnecessary.

To use it effectively, ensure four things:

1. **Constructor signatures match strictly** in parameter count, position, Java types, and nullability for every JPQL expression. Specifically, `COUNT` returns `Long`, `AVG` returns `Double`, and `LEFT JOIN` can produce nulls.
2. **One projection row yields one DTO.** To-many JOINs multiply rows; `SELECT NEW` does not automatically assemble nested `List`s of children. Use `GROUP BY`, `EXISTS`, `DISTINCT`, or explicit DTO grouping as required.
3. **DTOs are not managed by JPA.** They fit reading and transporting data; writes still require managed entities, transactions, and proper validation/authorization.
4. **Performance comes from actual query shape.** Project fewer columns, join at the right cardinality, filter with good indexes, and paginate the proper unit. Constructor expressions shape query output—they do not replace thoughtful SQL/JPQL design.

When a system needs lean, strongly typed results with minimal persistence context coupling, **`SELECT NEW DTO`** is an essential tool in the advanced JPQL toolkit. Match it to the **use case**, verify constructor signatures, and inspect what data actually comes back before optimizing further or exposing it in public APIs.
