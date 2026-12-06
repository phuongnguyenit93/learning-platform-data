# Choosing DTO Projections When Only Read Data Is Needed

## 1. Why doesn't every query need to load an entity?

In Hibernate ORM / Jakarta Persistence (JPA), the familiar way to read data is querying an entity:

~~~java
Product product = entityManager.find(Product.class, productId);
~~~

Entities fit when a use case needs to work with domain state: enforcing rules, mutating attributes, navigating associations, or letting Hibernate track changes via dirty checking.

Yet many screens and APIs need only a slice of data:

- A list page shows only ID, name, price, and thumbnail.
- A dashboard needs only total order count and monthly revenue.
- A search page needs only product name, category name, and in-stock status.
- A report needs only grouped data, quantities, and totals.
- An autocomplete API needs only ID and display label.

If you query entities for all of these scenarios, the application can load more columns and associations than necessary, populate the persistence context with many entities, and trigger N+1 when code accesses lazy relationships.

**DTO projections** allow querying only the needed values directly and packaging them into a read object (read model), without turning results into full managed entities.

This lesson focuses on choosing projections in a Hibernate/JPA context:

- Distinguishing entity queries, scalar projections, and DTO projections.
- Using JPQL constructor expressions, Java records, and Spring Data JPA interface projections.
- Using the Criteria API, `Tuple`, and native SQL when appropriate.
- Handling associations, aggregates, pagination, and duplicate rows from joins.
- Avoiding N+1, over-fetching, and projections that implicitly load entities.
- Choosing projections for read use cases and entities for write use cases.
- Understanding impacts on the persistence context, transactions, lazy loading, and performance.
- Testing queries and mappings against actual SQL.

> Examples use modern Jakarta Persistence and Hibernate ORM; some repository examples use Spring Data JPA. APIs, record support, native projections, and dynamic projections depend on your exact JPA/Hibernate/Spring Data versions. Always check the documentation for the version in your project.

## 2. How do entity queries and DTO projections differ?

Suppose we have a product entity:

~~~java
@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    @OneToMany(mappedBy = "product")
    private List<ProductImage> images = new ArrayList<>();

    @Version
    private long version;

    protected Product() {}

    public void changePrice(BigDecimal newPrice) {
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price must not be negative");
        }
        this.price = newPrice;
    }

    // getters ...
}
~~~

A list page needs only three fields:

~~~text
ID | Name | Price
---+------+------
10 | Java | 299.00
11 | SQL  | 199.00
~~~

### 2.1. Reading entities

~~~java
List<Product> products = entityManager.createQuery(
    "select p from Product p where p.active = true order by p.name",
    Product.class
).getResultList();
~~~

The result is `Product` entities managed in the current persistence context (if the query runs in an active context). Hibernate materializes entities per mapping, manages identity and dirty checking, and may set up proxies/collections for lazy associations.

If code afterwards does:

~~~java
for (Product product : products) {
    System.out.println(product.getCategory().getName());
}
~~~

each category access can trigger an extra query if the association is not yet loaded. With many products, this easily creates N+1.

### 2.2. Reading DTO projections

Declare a read model:

~~~java
public record ProductCard(
    Long id,
    String name,
    BigDecimal price
) {}
~~~

JPQL constructor expression:

~~~java
List<ProductCard> cards = entityManager.createQuery(
    "select new com.example.catalog.ProductCard(" +
    "p.id, p.name, p.price) " +
    "from Product p " +
    "where p.active = true " +
    "order by p.name",
    ProductCard.class
).getResultList();
~~~

The result is `ProductCard` objects containing the exact selected values. A DTO is not a `Product` entity and is not tracked by Hibernate as a managed entity. Mutating a DTO does not modify the `products` table.

SQL may take the shape:

~~~sql
SELECT p.id, p.name, p.price
FROM products p
WHERE p.active = true
ORDER BY p.name;
~~~

Actual columns, aliases, and syntax depend on mapping/dialect. The key point is that the query requests only the fields needed for the screen.

### 2.3. Comparison

| Criterion | Entity query | DTO projection |
|---|---|---|
| Result | Entity instance | Read object or scalar |
| Managed in persistence context | Yes, if queried in a context | No, DTO is not an entity |
| Dirty checking | Yes | No |
| Selected data | Per entity mapping and fetch plan | Per query's field list |
| Associations | Can be lazy/eager per mapping | Retrieves only values selected by the query |
| Best suited for | Use cases modifying domain state | Lists, reports, read APIs |
| Can be persisted/removed directly | Entities participate in lifecycle | DTOs are not entities |
| Result structure | Coupled to domain/persistence model | Tailored to display/read needs |

**This does not mean DTO projections are always faster than entity queries.** For a simple single-entity query with a good fetch plan and small context, the difference may be negligible. Projections shine when they avoid loading many unused columns, associations, or entities. Measure SQL, row counts, round-trips, memory, and mapping time on real workloads.

## 3. When should you choose a DTO projection?

A helpful way to decide is starting from the goal of the use case.

### 3.1. Use DTOs when only displaying or returning data

Examples:

- Product card: ID, name, price.
- Order list: order code, creation date, status, total amount.
- Customer search result: ID, name, email.
- Dashboard: count, sum, average.
- Reports: grouped by month, type, or region.
- Autocomplete: ID and label.
- API read response: a stable data structure without domain methods.

In these cases, a DTO describes the exact data contract of the use case. Queries do not need to load an entire entity graph just to turn it into JSON.

### 3.2. Use entities when behavior and state mutation are needed

Example updating a price:

~~~java
@Transactional
public void changeProductPrice(Long id, BigDecimal newPrice) {
    Product product = entityManager.find(Product.class, id);
    if (product == null) {
        throw new EntityNotFoundException("Product not found");
    }

    product.changePrice(newPrice);
}
~~~

Entities help here because domain methods enforce invariants and Hibernate dirty-checks changes. If you only fetched `ProductCard`, changing the price on the DTO would not update the entity.

### 3.3. Combining entities and DTOs in the same application

~~~text
Read use case:
  Query -> DTO projection -> API response

Write use case:
  Command/ID -> load managed entity
              -> domain behavior
              -> flush/commit
~~~

You do not need to force the whole application to use only DTOs or only entities. Choose the result shape fitting the job.

### 3.4. Mapping entities to DTOs after loading is not a DTO projection

~~~java
List<Product> products = repository.findAll();

return products.stream()
    .map(p -> new ProductResponse(
        p.getId(),
        p.getName(),
        p.getCategory().getName()
    ))
    .toList();
~~~

This is Java-layer entity-to-DTO mapping, not a database DTO projection. Hibernate still loads `Product` entities and may query `category` one by one. If `Product` has many fields/associations, mapping after loading does not reduce what was read.

When the goal is retrieving just ID, name, and category name, consider querying a projection directly.

## 4. JPQL constructor expressions: standard and controllable

JPA supports constructor expressions using the `new` keyword:

~~~sql
select new com.example.catalog.ProductCard(p.id, p.name, p.price)
from Product p
where p.active = true
~~~

### 4.1. Basic rules

- The class name after `new` must be the fully qualified class name (FQCN), including package.
- The constructor must accept parameters in the exact order and compatible types matching the `SELECT` expressions.
- Parameter count must match the invoked constructor.
- DTO parameter names do not have to match aliases or entity field names.
- Constructor expressions instantiate result objects; those objects do not become managed entities merely because JPQL created them.
- The query still uses entity names and Java properties, not raw SQL table/column names like native SQL.

Class-based DTO:

~~~java
package com.example.catalog;

public class ProductCard {
    private final Long id;
    private final String name;
    private final BigDecimal price;

    public ProductCard(Long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
}
~~~

JPQL:

~~~java
List<ProductCard> cards = em.createQuery(
    "select new com.example.catalog.ProductCard(p.id, p.name, p.price) " +
    "from Product p where p.active = true",
    ProductCard.class
).getResultList();
~~~

### 4.2. Java records suit immutable read models

~~~java
public record ProductCard(
    Long id,
    String name,
    BigDecimal price
) {}
~~~

Records provide a canonical constructor, accessors, and value-based semantics convenient for read data. Constructor expressions can instantiate records if the provider supports the matching constructor and parameter types match.

Records are shallowly immutable at the component reference level: if a component is a mutable collection, that collection itself can still be mutated. For simple read DTOs holding IDs, `String`, `BigDecimal`, `LocalDate`, `Instant`, and value types, records generally fit well.

If your project uses an older JPA/Hibernate version, verify constructor projection support for records rather than assuming all providers support them identically.

### 4.3. Aliases are not required for constructor expressions

With constructor expressions, expression order is what determines the match:

~~~java
select new com.example.catalog.ProductCard(
    p.id, p.name, p.price
)
~~~

Swapping the order to `p.name, p.id, p.price` will no longer match the constructor. Aliases help interface projections/`Tuple`, not constructor signatures.

### 4.4. Constructor projections with joins

A screen needing the category name:

~~~java
public record ProductCard(
    Long id,
    String name,
    BigDecimal price,
    String categoryName
) {}
~~~

JPQL:

~~~java
List<ProductCard> cards = em.createQuery(
    "select new com.example.catalog.ProductCard(" +
    "p.id, p.name, p.price, c.name) " +
    "from Product p " +
    "left join p.category c " +
    "where p.active = true " +
    "order by p.name",
    ProductCard.class
).getResultList();
~~~

`LEFT JOIN` preserves products without a category; `categoryName` can be null. Using `JOIN` (inner join) excludes products lacking a category.

### 4.5. Constructor expressions with nullable values

If a category may be absent, the DTO constructor must accept null values:

~~~java
public record ProductCard(
    Long id,
    String name,
    BigDecimal price,
    String categoryName
) {}
~~~

Do not use primitives like `long`, `int`, or `double` for components that can be null. Use wrappers (`Long`, `Integer`, `Double`) or specify a fallback value in the query.

You can use `coalesce` when business rules explicitly want a default string:

~~~sql
select new com.example.catalog.ProductCard(
    p.id, p.name, p.price, coalesce(c.name, 'Uncategorized')
)
from Product p left join p.category c
~~~

Do not use `coalesce` merely to mask the distinction between "no category" and "category named empty/default".

## 5. Scalar projections: when only a few values are needed

If the result is a single value, a dedicated DTO is unnecessary.

### 5.1. Single column

~~~java
List<String> names = em.createQuery(
    "select p.name from Product p where p.active = true",
    String.class
).getResultList();
~~~

### 5.2. Single aggregate value

~~~java
Long count = em.createQuery(
    "select count(p) from Product p where p.active = true",
    Long.class
).getSingleResult();
~~~

~~~java
BigDecimal total = em.createQuery(
    "select sum(p.price) from Product p where p.active = true",
    BigDecimal.class
).getSingleResult();
~~~

With `sum`, the result can be null when no matching rows exist, depending on expression type and database/provider semantics. Decide how to handle null; you can use `coalesce` or wrapper logic.

### 5.3. Multiple scalars via Object[] or Tuple

A multi-expression query:

~~~java
List<Object[]> rows = em.createQuery(
    "select p.id, p.name, p.price from Product p",
    Object[].class
).getResultList();
~~~

This is simple yet hard to read because you must track indices:

~~~java
Long id = (Long) row[0];
String name = (String) row[1];
BigDecimal price = (BigDecimal) row[2];
~~~

You can use `Tuple` to access fields by alias:

~~~java
List<Tuple> rows = em.createQuery(
    "select p.id as id, p.name as name, p.price as price " +
    "from Product p",
    Tuple.class
).getResultList();

for (Tuple row : rows) {
    Long id = row.get("id", Long.class);
    String name = row.get("name", String.class);
    BigDecimal price = row.get("price", BigDecimal.class);
}
~~~

`Tuple` fits dynamic queries or column counts varying by condition. For fixed, widely used read models, DTOs/records usually express contracts more cleanly and prevent cast/index errors.

## 6. Spring Data JPA interface projections

Spring Data JPA adds interface-based projections. This is a Spring Data feature, not a standard DTO mechanism defined by Jakarta Persistence.

### 6.1. Closed interface projections

Declare an interface:

~~~java
public interface ProductCardView {
    Long getId();
    String getName();
    BigDecimal getPrice();
}
~~~

Repository:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    List<ProductCardView> findByActiveTrueOrderByNameAsc();
}
~~~

Spring Data can create projection proxies and select only the required attributes for closed projections in eligible cases. Inspect the generated SQL; do not assume every nested property translates into an optimal query.

### 6.2. Projections with @Query and aliases

~~~java
public interface ProductCategoryView {
    Long getId();
    String getProductName();
    String getCategoryName();
}
~~~

~~~java
@Query("""
    select p.id as id,
           p.name as productName,
           c.name as categoryName
    from Product p
    left join p.category c
    where p.active = true
    order by p.name
    """)
List<ProductCategoryView> findActiveProductCards();
~~~

Aliases must match projection property/accessor names per Spring Data mapping rules. With native queries, pay close attention to column aliases because databases may return snake_case or lowercase names; do not assume automatic camel-case mapping across all versions/providers.

### 6.3. Closed projections vs. open projections

Closed projections declare only accessors mapping to concrete attributes:

~~~java
public interface ProductNameView {
    String getName();
}
~~~

Open projections can use SpEL to compute from `target`:

~~~java
public interface ProductLabel {
    @Value("#{target.name + ' - ' + target.price}")
    String getLabel();
}
~~~

Open projections need access to the target entity to evaluate the expression and can force the provider to load more data. When the goal is a query fetching only a few columns, closed projections or explicit DTO queries are usually more predictable.

### 6.4. Nested interface projections

You can declare:

~~~java
public interface ProductWithCategory {
    Long getId();
    String getName();
    CategoryView getCategory();

    interface CategoryView {
        Long getId();
        String getName();
    }
}
~~~

Nested projections are handy for nested result shapes. However, how Spring Data generates joins and materializes projections depends on projection kind, query, mapping, and version. Especially with collection/to-many associations, nested projections can produce multiple rows or wide joins. When you need exact control over columns and joins, explicit JPQL constructor expressions are usually clearer.

## 7. Class-based projections in Spring Data JPA

Besides interfaces, Spring Data JPA supports DTO class/record projections.

~~~java
public record ProductSummary(
    Long id,
    String name,
    BigDecimal price
) {}
~~~

A repository method can use a query:

~~~java
@Query("""
    select new com.example.catalog.ProductSummary(
        p.id, p.name, p.price
    )
    from Product p
    where p.active = true
    order by p.name
    """)
List<ProductSummary> findActiveSummaries();
~~~

Spring Data can also infer constructor projections from derived queries in eligible cases. If a DTO has multiple constructors, you may need to mark the target constructor with Spring Data's appropriate annotation (e.g., `@PersistenceCreator`) depending on version.

### 7.1. Dynamic projections

A repository can let the caller pick the projection type:

~~~java
<T> Collection<T> findByCategoryId(Long categoryId, Class<T> type);
~~~

Callers can request either entities or a supported projection type:

~~~java
Collection<Product> entities =
    repository.findByCategoryId(categoryId, Product.class);

Collection<ProductSummary> summaries =
    repository.findByCategoryId(categoryId, ProductSummary.class);
~~~

Dynamic projections are useful when multiple callers need different read shapes from the same filter condition. However, avoid turning repositories into arbitrary projection APIs for everything: complex queries, aggregates, and custom joins are usually easier to maintain as clearly named dedicated methods/queries.

## 8. Criteria API and DTO projections

When queries are built dynamically from filters, the Criteria API can instantiate DTOs via `CriteriaBuilder.construct`.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ProductCard> cq = cb.createQuery(ProductCard.class);
Root<Product> product = cq.from(Product.class);

cq.select(cb.construct(
    ProductCard.class,
    product.get("id"),
    product.get("name"),
    product.get("price")
));

cq.where(cb.isTrue(product.get("active")));
cq.orderBy(cb.asc(product.get("name")));

List<ProductCard> result = em.createQuery(cq).getResultList();
~~~

`construct` locates a constructor matching the passed expressions in order. Parameter types and ordering must still match the DTO.

### 8.1. Criteria with joins

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ProductCard> cq = cb.createQuery(ProductCard.class);
Root<Product> product = cq.from(Product.class);
Join<Product, Category> category =
    product.join("category", JoinType.LEFT);

cq.select(cb.construct(
    ProductCard.class,
    product.get("id"),
    product.get("name"),
    product.get("price"),
    category.get("name")
));

cq.where(cb.isTrue(product.get("active")));
~~~

This example requires `ProductCard` to have a matching four-parameter constructor. The Criteria API lets you assemble predicates, joins, and sorting dynamically while still returning DTOs.

For queries with only a few fixed conditions, JPQL is usually easier to read. Criteria fits when many optional filters must be composed programmatically.

## 9. Aggregate projections for reports and dashboards

DTO projections are not limited to single entity rows. They are especially valuable for aggregated data.

Suppose `Order` has `createdAt`, `status`, and `totalAmount`. A dashboard needs monthly revenue and order counts:

~~~java
public record MonthlySales(
    Integer year,
    Integer month,
    Long orderCount,
    BigDecimal revenue
) {}
~~~

Illustrative JPQL:

~~~java
List<MonthlySales> rows = em.createQuery(
    "select new com.example.reporting.MonthlySales(" +
    "year(o.createdAt), month(o.createdAt), count(o), sum(o.totalAmount)) " +
    "from Order o " +
    "where o.status = :status " +
    "group by year(o.createdAt), month(o.createdAt) " +
    "order by year(o.createdAt), month(o.createdAt)",
    MonthlySales.class
).setParameter("status", OrderStatus.COMPLETED)
 .getResultList();
~~~

JPQL supports date functions like `year`/`month` depending on language/provider capabilities; if query functions are not portable or your database has specific time-bucketing rules, consider supported functions or native SQL.

### 9.1. Why are aggregate projections more economical?

If you only need order count and total revenue, there is no need to load every `Order` entity and sum in Java:

~~~java
List<Order> orders = ...;
BigDecimal revenue = orders.stream()
    .map(Order::getTotalAmount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

That loads many rows/entities, consumes memory, and can trigger unneeded associations. Aggregating in the database lets the DB compute `COUNT`/`SUM` and return a far smaller set of summary rows.

### 9.2. Nulls in aggregates

Some aggregate functions like `SUM` can return null when no input rows match. DTOs should use nullable wrapper/value types, or queries can use `coalesce` when business rules specify a default:

~~~sql
coalesce(sum(o.totalAmount), 0)
~~~

Numeric types of aggregate expressions must match the constructor. For instance, `count` returns `Long`; do not declare a constructor taking `Integer` expecting automatic conversion across all providers.

## 10. Projections across associations: joins can multiply row counts

Suppose `Product` has many `ProductImage`s. Query:

~~~sql
select p.id, p.name, i.url
from Product p
left join p.images i
~~~

One product with three images yields three result rows. A DTO like:

~~~java
public record ProductImageRow(
    Long productId,
    String productName,
    String imageUrl
) {}
~~~

will produce three DTOs for the same product. This is the accurate relational result of a to-many relationship, though it may not match wanting one `Product` DTO containing a collection of images.

### 10.1. Constructor DTOs do not automatically group collections

A JPQL constructor expression instantiates one result per matching row/tuple. It does not automatically collapse multiple rows into one DTO with a nested collection merely because the DTO has a `List` component.

Options include:

- Return flat row DTOs, then group by product ID in the service layer.
- Run a second query fetching images for the list of product IDs.
- Use database aggregation such as JSON aggregation if native SQL and DB coupling are acceptable.
- Use an entity fetch plan when a full aggregate/domain graph is genuinely needed.
- Design a denormalized/materialized read model for complex reports.

### 10.2. Two queries to avoid Cartesian multiplication

A usually controllable pattern:

1. Query the product page into `ProductCard` DTOs.
2. Extract the ID list.
3. Query all images belonging to those IDs.
4. Group images by product ID in Java.
5. Assemble the response DTOs.

~~~java
public record ProductImageView(Long productId, String url) {}

public record ProductDetails(
    Long id,
    String name,
    BigDecimal price,
    List<String> imageUrls
) {}
~~~

Images JPQL:

~~~java
List<ProductImageView> images = em.createQuery(
    "select new com.example.catalog.ProductImageView(p.id, i.url) " +
    "from Product p join p.images i " +
    "where p.id in :ids",
    ProductImageView.class
).setParameter("ids", productIds).getResultList();
~~~

Then group by `productId`. If the ID list is empty, handle it separately to avoid running an `IN :ids` query with an empty collection, as behavior varies across providers/databases.

Two queries avoid N+1 because query count stays constant per page rather than one query per product. However, data can mutate between the two queries if transaction isolation permits it; if a consistent snapshot is required, choose appropriate transaction/isolation boundaries.

## 11. DTO projections and N+1

N+1 commonly appears when one query loads N entities, and code accesses lazy associations causing extra queries.

~~~java
List<Product> products = em.createQuery(
    "select p from Product p where p.active = true",
    Product.class
).getResultList();

for (Product p : products) {
    System.out.println(p.getCategory().getName());
}
~~~

This can produce:
- 1 query fetching products.
- N queries fetching categories if not yet in context/cache and each association needs initialization.

### 11.1. Projection joining needed fields directly

~~~java
public record ProductCategoryCard(
    Long id,
    String name,
    BigDecimal price,
    String categoryName
) {}
~~~

~~~java
List<ProductCategoryCard> cards = em.createQuery(
    "select new com.example.catalog.ProductCategoryCard(" +
    "p.id, p.name, p.price, c.name) " +
    "from Product p " +
    "left join p.category c " +
    "where p.active = true",
    ProductCategoryCard.class
).getResultList();
~~~

The query retrieves category data in the same SQL statement, eliminating lazy-loading categories per `Product` entity.

### 11.2. Projections do not automatically eliminate every N+1

If a service proceeds to query another association per DTO:

~~~java
for (ProductCategoryCard card : cards) {
    Long stock = inventoryRepository.findStock(card.id());
}
~~~

it still creates N+1 at the repository/service layer. A DTO projection only controls the query it executes; it does not automatically batch separate independent queries.

Solutions:
- Join or subquery inside the projection query if appropriate.
- Fetch all secondary data in bulk by ID list.
- Use an aggregate query returning one row per key.
- Design a read model tailored to the use case.
- Check SQL counts in integration tests/logs.

### 11.3. EntityGraph and fetch joins are alternative options

If the use case needs full entities and associations for domain operations, use `JOIN FETCH` or `@EntityGraph`. Those adjust an entity query's fetch plan, rather than acting as DTO projections.

~~~java
List<Product> products = em.createQuery(
    "select p from Product p " +
    "left join fetch p.category " +
    "where p.active = true",
    Product.class
).getResultList();
~~~

The result remains managed `Product` entities. If you only need category names for a response, a DTO projection usually states that read intent more clearly.

## 12. Pagination with DTO projections

DTO projections fit paginated list screens well.

### 12.1. JPA setFirstResult/setMaxResults

~~~java
TypedQuery<ProductCard> query = em.createQuery(
    "select new com.example.catalog.ProductCard(p.id, p.name, p.price) " +
    "from Product p " +
    "where p.active = true " +
    "order by p.name, p.id",
    ProductCard.class
);

List<ProductCard> page = query
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

Adding `p.id` as a tie-breaker keeps ordering deterministic when multiple products share the same name. Without `ORDER BY`, databases do not guarantee row ordering across executions.

### 12.2. Spring Data Page

~~~java
@Query(
    value = """
        select new com.example.catalog.ProductSummary(
            p.id, p.name, p.price
        )
        from Product p
        where p.active = true
        """,
    countQuery = """
        select count(p)
        from Product p
        where p.active = true
        """
)
Page<ProductSummary> findActiveSummaries(Pageable pageable);
~~~

`Page` usually needs an extra count query to compute total results/pages. You can use `Slice` if the UI only needs to know whether a next page exists without needing total row count, thereby skipping the count query in some cases.

### 12.3. Pagination with to-many joins

Be cautious with queries like:

~~~sql
select p from Product p
left join fetch p.images
order by p.id
~~~

If one product has multiple images, SQL rows multiply. Database pagination over joined rows does not equal pagination over product identities. Hibernate may handle collection fetch pagination specially, sometimes loading many rows and limiting in memory or logging warnings depending on configuration/version.

The same issue applies to DTO projections if the query joins a to-many association: one `Product` can span multiple rows, causing the page limit to count joined rows rather than unique products.

Usually the safe approach is:
1. Paginate parent IDs/DTOs first.
2. Query to-many data for the page's IDs.
3. Merge results in Java.

### 12.4. Count queries must reflect exact filter conditions

If a query has a to-many join causing one product to appear multiple times, the count may need `count(distinct p.id)`. The count query does not have to mirror the select query verbatim; it must count the exact unit being displayed.

## 13. Native SQL and DTO projections

JPQL is convenient and more portable when queries can be expressed in the entity model. Yet reports may need:
- Window functions.
- CTEs.
- JSON aggregation.
- Database-specific date functions.
- Hints or specialized optimizations.
- Joins to views or tables not mapped as entities.

In those cases, native SQL can fit.

### 13.1. Native queries with scalar results

~~~java
List<Object[]> rows = em.createNativeQuery(
    "select id, name, price from products where active = true"
).getResultList();
~~~

`Object[]` elements depend on JDBC/DB types, requiring careful casting. For long-lived queries, explicit mapping is easier to maintain.

### 13.2. @SqlResultSetMapping and ConstructorResult

JPA supports declaring a mapping from native query results to a DTO constructor:

~~~java
@SqlResultSetMapping(
    name = "ProductSummaryMapping",
    classes = @ConstructorResult(
        targetClass = ProductSummary.class,
        columns = {
            @ColumnResult(name = "id", type = Long.class),
            @ColumnResult(name = "name", type = String.class),
            @ColumnResult(name = "price", type = BigDecimal.class)
        }
    )
)
@Entity
@Table(name = "products")
public class Product {
    // Entity mapping...
}
~~~

Usage:

~~~java
List<ProductSummary> summaries = em.createNativeQuery(
    "select id, name, price from products where active = true",
    "ProductSummaryMapping"
).getResultList();
~~~

Mappings must be declared where the provider scans metadata per JPA rules. Column aliases in native SQL must match `@ColumnResult(name=...)`. Type conversion can depend on dialect/driver; test numeric, timestamp, enum, and null types.

### 13.3. Spring Data interface projections with native queries

~~~java
public interface ProductSummaryView {
    Long getId();
    String getName();
    BigDecimal getPrice();
}
~~~

~~~java
@Query(
    value = """
        select p.id as id,
               p.name as name,
               p.price as price
        from products p
        where p.active = true
        """,
    nativeQuery = true
)
List<ProductSummaryView> findActiveSummaryViews();
~~~

Aliases are used to map to accessors. Column/alias naming and camel-case rules can differ across DBs and Spring Data versions; declare aliases explicitly and test in practice.

If native results need nested structures or complex mappings, `@SqlResultSetMapping`, DTO classes, or explicit service/read-model mapping are usually easier to control than interface projections.

### 13.4. Do not return entities from native results if only a DTO is needed

If a native query returns an entity class, Hibernate materializes entities per mapping and may place them into the persistence context. That differs from constructor/scalar result mappings. Decide on the exact result type before choosing an API.

## 14. Are DTO projections truly read-only?

DTOs are normally used as read models, yet "read-only" is a design-level role, not an automatic database constraint.

### 14.1. DTOs are not dirty-checked

~~~java
ProductCard card = ...;
// card is a DTO, not a managed Product.
~~~

Mutating a DTO (if mutable) generates no SQL `UPDATE`. Hibernate does not track DTOs in the persistence context.

### 14.2. Entities selected inside a DTO can still be managed

JPQL can return an entity inside a constructor expression:

~~~java
public record ProductAndCategory(
    Product product,
    String categoryName
) {}
~~~

~~~java
select new com.example.catalog.ProductAndCategory(p, c.name)
from Product p left join p.category c
~~~

Here `Product` is an entity selected as a component; it can still be a managed entity in the context. Never assume "constructor DTO means everything inside is detached/read-only". If a DTO holds entity references, lifecycle tracking and lazy associations on those entities still apply.

When you want a pure data read model, select scalar/value fields instead of embedding entities inside DTOs.

### 14.3. @Transactional(readOnly = true) is not a database write-prevention guarantee

In Spring:

~~~java
@Transactional(readOnly = true)
public List<ProductCard> findCards() {
    // ...
}
~~~

`readOnly = true` is a hint/optimization for the transaction manager/provider and can affect flush behavior depending on configuration. It does not replace database permissions, guarantee all write SQL is blocked, or turn entities into DTOs. If writes must be strictly impossible, enforce DB permissions, architecture, and transaction policies.

### 14.4. DTOs do not automatically solve consistency

A DTO projection reflects query results at a point in time per transaction/isolation and cache behavior. If a query has multiple parts or two queries assemble data, concurrent modifications can cause results not to reflect a single snapshot unless isolation guarantees it.

If a read model requires a consistent snapshot, define transaction boundaries/isolation and query structure. Projections only define the shape of returned data.

## 15. Common mapping and data-type errors

### 15.1. Constructor mismatch

Query:

~~~sql
select new com.example.ProductCard(p.id, p.name, p.price)
~~~

DTO:

~~~java
public ProductCard(String name, Long id, BigDecimal price) { ... }
~~~

Mismatched order/types can make the query fail at parse or execution time. Align:
- Number of `SELECT` expressions.
- Expression order.
- Compatible Java types.
- Public/accessible constructor per provider requirements.

### 15.2. Primitives and NULL

If `category.name` is null while a DTO constructor expects a primitive (inapplicable to `String`, yet applicable to numeric/boolean fields) or a primitive component corresponds to a nullable column, mapping can fail or misrepresent data. Use wrapper types whenever values can be null and define defaults in domain/query only when genuinely needed.

### 15.3. Enums and converters

If an entity uses `@Enumerated` or `AttributeConverter`, JPQL projections of enum attributes generally return the attribute's Java type. Native queries may return raw DB types such as `VARCHAR` or integer; mapping must align converter/driver and DTO constructor.

Do not assume native results automatically invoke converters identically to entity attribute paths in every case. Verify provider behavior or use explicit result mapping.

### 15.4. Date/time and timezones

`LocalDate`, `LocalDateTime`, `Instant`, and `OffsetDateTime` have different semantics. In native SQL projections, JDBC drivers and DB column types affect conversion. Do not arbitrarily coerce `Instant` into strings if the API needs timestamps with clear timezone semantics.

### 15.5. BigDecimal and numeric precision

For money, use `BigDecimal` and `DECIMAL`/`NUMERIC` columns with proper precision/scale. Aggregates can have different precision from source columns. DTOs should accept matching types and never use `double` for exact monetary values.

### 15.6. Alias names and case sensitivity

Native SQL can cause the DB to normalize aliases. If a projection uses accessor `getProductName()`, supply alias `productName` or follow conventions supported by Spring Data. Avoid relying on unverified implicit mappings.

## 16. Query projections and performance: what to measure?

Projections can reduce data volume and entity hydration, yet do not automatically guarantee fast queries. A projection joining many tables or aggregating unindexed columns can still be slow.

When comparing entity queries and DTO queries, inspect:

1. **SQL statement count:** is there N+1?
2. **Column count:** is the query pulling unneeded fields/LOBs?
3. **Row count:** is a to-many join multiplying rows?
4. **Execution plan:** is the DB using appropriate indexes, join orders, and predicates?
5. **Network payload:** is the data returned from DB large?
6. **Hydration/memory:** are thousands of unneeded entities and associations being materialized?
7. **Mapping cost:** is constructor/proxy/DTO mapping overhead significant?
8. **Pagination/count:** are there extra count queries or large `OFFSET`s?
9. **Caching:** are benchmarks skewed by first-level/second-level/query caches?
10. **Consistency:** are multiple queries assembling DTOs and do they require a consistent snapshot?

### 16.1. SQL logging

In dev/test environments, enable SQL logging per your Hibernate version to confirm:
- Which columns are `SELECT`ed.
- Which joins execute.
- Whether extra queries trigger when calling accessors.
- Whether bulk queries synchronize context.
- Whether count queries run with `Page`.

Do not enable bind parameter logs containing sensitive data in production without protection policies.

### 16.2. Measure on representative data

Small datasets hide N+1 and missing indexes. Measure with:
- Near-realistic row counts.
- Realistic association distributions (children per parent).
- Null/optional relationship ratios.
- Common filters and sorts.
- Realistic page sizes.
- Warm/cold cache states matching production behavior.

Do not pick projections solely by line count or assuming "fewer columns is always faster". Verify query plans and real timings.

## 17. Cases where alternatives should be considered

### 17.1. When aggregate state must be mutated

If a use case must enforce multiple business invariants, update multiple related entities, and publish domain events, loading the managed aggregate is usually better than a DTO projection. Do not use read DTOs as command models.

### 17.2. When multiple nested collections are needed

A large DTO containing child lists, grandchild lists, and multiple to-many relationships can create row-multiplying SQL joins or require complex grouping. Consider:
- Parent DTO page + child queries by ID.
- Multiple flat projections grouped in code.
- Entity graphs when a domain graph is needed.
- Denormalized/materialized read models.
- Native SQL JSON aggregation if DB coupling is acceptable.

### 17.3. Complex dynamic queries

Criteria API, QueryDSL, or Specifications help compose predicates. If query structure becomes too complex for readable constructor expressions, split query builders or use `Tuple`/clear native mappings. You do not have to cram every query into one long repository method.

### 17.4. When report results need caching

DTO projections do not automatically provide caching. If report data rarely changes and is cacheable, define clear cache keys, TTL, invalidation, and consistency. Hibernate's query cache and application caches have different lifecycles; do not conflate them with the persistence context.

## 18. Process for choosing a projection for a use case

A practical process:

1. Write down the exact fields the API/screen needs.
2. Identify data sources and which associations need joining.
3. Determine whether each result corresponds to an entity, a joined row, or an aggregate group.
4. Choose scalar, DTO constructor, Spring interface projection, `Tuple`, or native mapping.
5. Determine nullability and Java types for every field.
6. Determine sort, pagination, and count semantics.
7. Verify the query causes no N+1 or unintended row multiplication.
8. Check whether the DTO embeds managed entities or only value fields.
9. Define transaction/isolation if results combine multiple queries.
10. Measure SQL, execution plans, and memory on representative data.

### Example: product search screen

Requirements:
- Fetch only active products.
- Filter by name keyword.
- Display ID, name, price, and category name.
- Sort by name, ID.
- Return a page of 20 results.

DTO:

~~~java
public record ProductSearchRow(
    Long id,
    String name,
    BigDecimal price,
    String categoryName
) {}
~~~

JPQL:

~~~java
TypedQuery<ProductSearchRow> query = em.createQuery(
    "select new com.example.catalog.ProductSearchRow(" +
    "p.id, p.name, p.price, c.name) " +
    "from Product p " +
    "left join p.category c " +
    "where p.active = true " +
    "and lower(p.name) like :keyword " +
    "order by p.name, p.id",
    ProductSearchRow.class
);

List<ProductSearchRow> rows = query
    .setParameter("keyword", "%" + keyword.toLowerCase(Locale.ROOT) + "%")
    .setFirstResult(offset)
    .setMaxResults(20)
    .getResultList();
~~~

This is a flat DTO query:
- No need to load `Product` entities.
- `Category` is joined solely to read its name.
- Products without a category are still returned via `LEFT JOIN`.
- ID serves as a sort tie-breaker.
- `page * 20` needs overflow/input bounds checking in production code.
- `%keyword%` may not use a standard B-tree index; for large searches, consider full-text/trigram/appropriate DB indexing.

If the API needs total result count, run a count query with the same predicates; if it only needs `hasNext`, fetch `pageSize + 1` or use Spring Data `Slice`.

## 19. Common errors when using DTO projections

| Symptom | Possible cause | Resolution |
|---|---|---|
| Query reports constructor not found | FQCN, parameter count, order, or type mismatch | Check constructor expression and DTO |
| DTO receives null despite entity having data | `LEFT JOIN`, alias, nullability, or mapping | Inspect join/predicate and SQL |
| DTO query still triggers N+1 | Another query/service loads associations per row | Join/project or batch-query by IDs |
| Projection returns multiple rows per parent | To-many join multiplies rows | Group, separate child query, or aggregate |
| Page has fewer parents than `pageSize` | Pagination applied over joined rows | Page parent IDs first, then load children |
| Native interface projection returns null | Alias/case mismatches accessor | Set explicit aliases, check version |
| DTO mapping fails on aggregates | `count`/`sum` types mismatch constructor | Use `Long`, `BigDecimal`, and handle nulls |
| `find()` returns stale entity after native update | First-level cache still holds managed instance | Refresh/clear/fresh context carefully |
| DTO does not persist changes | DTO is not a managed entity | Use command service and load entity |
| DTO containing entity still lazy-loads | DTO component is a managed entity/proxy | Select only scalar/value fields for pure read models |
| `@Transactional(readOnly=true)` still runs write SQL | `readOnly` is a hint, not DB permission | Enforce DB permissions and transaction policies |
| DTO query slower than entity query | Join/aggregate/plan or missing index | Inspect execution plan and row counts |
| Count page is very slow | Complex count query or duplicate join | Optimize count, `distinct`, or `Slice` if fitting |
| Native projection has wrong timezone/precision | JDBC/DB type conversion | Map types explicitly, test on real DB/driver |
| Record projection fails on older version | Provider lacks desired constructor/type support | Use class constructor DTO or upgrade appropriately |

## 20. Practice exercises

### Exercise 1 — Simple list

A screen needs only ID, name, and price of 50 products.

**Question:** should you query entities and map to DTOs, or use a constructor projection?

**Guidance:** If domain behavior/associations are unneeded, a direct DTO projection usually avoids loading unneeded state. Compare actual SQL to confirm.

### Exercise 2 — Updating price

A service must validate non-negative price, check product status, and update the price.

**Question:** can a DTO projection replace an entity query?

**Guidance:** Do not use read DTOs as command models. Load the managed `Product`, call domain methods, and let Hibernate dirty-check.

### Exercise 3 — Optional category

A `Product` may lack a `Category`. The DTO query uses `INNER JOIN`.

**Question:** do products without a category appear?

**Answer:** No. Use `LEFT JOIN` if those products must be kept and accept a null `categoryName`.

### Exercise 4 — Constructor mismatch

Query selects `(p.id, p.name, p.price)`, while DTO constructor accepts `(String, Long, BigDecimal)`.

**Question:** where is the bug?

**Answer:** Constructor order/types do not match `SELECT` expressions. Fix the signature or query order.

### Exercise 5 — N+1

A query loads 100 `Product` entities and calls `getCategory().getName()` on each.

**Question:** how does a DTO projection solve this?

**Guidance:** Join `category` and select `c.name` directly into the DTO, or use an appropriate fetch plan if entities are still needed.

### Exercise 6 — To-many join

Each `Product` has 4 `Image`s. A DTO query joining `images` returns 4 rows for that `Product`.

**Question:** does a constructor expression automatically collapse them into one DTO with 4 URLs?

**Answer:** No. It instantiates one result per row. You need grouping, a second query, or another aggregation/read model.

### Exercise 7 — Pagination

Querying a page of `Product`s with `left join fetch p.images`.

**Question:** why can pagination be inaccurate or inefficient?

**Guidance:** Joining collections multiplies SQL rows. Paginate parent IDs/DTOs first, then fetch children by IDs.

### Exercise 8 — Aggregates

A dashboard needs only order count and total amount.

**Question:** should you load all `Order` entities and sum them in Java?

**Guidance:** Usually not. Use `count`, `sum`, `group by`, and DTO projection so the DB computes aggregates.

### Exercise 9 — Spring interface projection

An interface has `@Value` SpEL accessing `target.category.name`.

**Question:** is it guaranteed to select only the three declared columns?

**Guidance:** No. Open projections may need the target entity and related data. Use closed projections or explicit queries when strict control is needed.

### Exercise 10 — Native SQL

A report requires PostgreSQL-specific window functions and JSON aggregation.

**Question:** should you try forcing a JPQL constructor expression?

**Guidance:** Not required. Native SQL fits when DB-specific features are needed; use explicit result mappings and test on the real DB/driver.

### Exercise 11 — DTO holding an entity

`ProductAndCategory` record holds component `Product product`.

**Question:** can the entire record be treated as detached/read-only?

**Guidance:** No. The `Product` component can still be a managed entity; lazy loading and lifecycle tracking still apply to it.

### Exercise 12 — Two queries assembling a response

Query 1 retrieves a page of `Product`s; query 2 retrieves images by IDs.

**Question:** is the data guaranteed to come from the same snapshot?

**Guidance:** Not automatically. Define transaction boundaries/isolation and account for data changing between the two queries.

## 21. Key takeaways

DTO projections fit when a use case **only needs specific read data**. They let queries select exact fields, join exact associations, and return a read model that does not participate in the persistence context.

Main options:

- **Scalar projection:** a few individual values such as `String`, `Long`, `BigDecimal`.
- **JPQL constructor expression:** DTO class/record with an explicit constructor.
- **Spring Data interface projection:** accessor-based read view, useful for repository queries.
- **Criteria construct:** DTO projection inside dynamically constructed queries.
- **`Tuple`/`Object[]`:** flexible multi-column results, requiring manual alias/index/type management.
- **Native SQL result mapping:** for database-specific queries or complex reports.

When using projections, still watch join cardinality, nullability, pagination, count queries, N+1 in other queries, transaction consistency, and data types. DTOs do not automatically fix every performance problem; they create the conditions for your application to read less, cleaner data.

**Rule of thumb:** use DTOs for read use cases with well-defined data shapes; use managed entities when domain behavior and state updates are required. Pick projections based on what the screen/API genuinely needs, then verify SQL and execution plans on your target database.

### Official references

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — JPQL constructor expressions, Criteria API, `Tuple`, native queries, and entity lifecycles.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — HQL/JPQL, projections, fetching, query execution, and version-specific performance.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — query projections, fetching, batching, and native query mapping.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — interface/class-based projections, dynamic projections, pagination, and repository queries.
- [Spring Data JPA Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html) — closed/open/nested/interface/DTO projections.
- [Jakarta Persistence API](https://jakarta.ee/specifications/persistence/) — `EntityManager`, `TypedQuery`, `CriteriaBuilder`, `Tuple`, and `SqlResultSetMapping`.

> JPQL/Criteria syntax and projection mapping capabilities depend on JPA provider/version. Interface projections and dynamic projections are Spring Data JPA features. Native SQL mappings depend on database, JDBC driver, and alias/type conversions. In production, inspect actual SQL and test against the exact deployed DBMS.
