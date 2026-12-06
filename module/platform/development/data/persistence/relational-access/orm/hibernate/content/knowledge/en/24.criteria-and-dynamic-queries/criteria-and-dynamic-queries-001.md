# Criteria API for Queries Built with Java Code in Hibernate

In Hibernate/Jakarta Persistence applications, many queries have a fixed structure: fetching an order by ID, finding a customer by email, counting paid orders. For those scenarios, string-based JPQL or HQL is usually easy to write and read. However, an advanced search screen can have dozens of optional criteria: customer name, date range, minimum/maximum total amount, order status, sort order, and pagination. Manually concatenating HQL strings in such situations easily leads to errors with whitespace, parentheses, parameter naming, or `AND/OR` logic.

**Jakarta Persistence Criteria API** allows representing a query using **Java objects** instead of a complete query string. Hibernate, as the JPA provider, receives the Criteria expression tree, interprets the entity mappings, and generates SQL for the configured database Dialect.

A typical Criteria query:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
        cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

cq.select(order)
  .where(cb.equal(order.get("status"), OrderStatus.PAID))
  .orderBy(cb.desc(order.get("createdAt")));

List<PurchaseOrder> results =
        entityManager.createQuery(cq).getResultList();
```

This is conceptually equivalent to JPQL:

```jpql
select o
from PurchaseOrder o
where o.status = :status
order by o.createdAt desc
```

The Criteria API is not a different database engine. It is a **way of building structured queries**; ultimately, Hibernate still compiles it to SQL. This lesson progresses from basic examples to dynamic queries, joins, DTO projections, aggregates, subqueries, pagination, bulk update/delete, type-safe metamodel, and important limitations in real-world systems.

## 1. When Should You Use the Criteria API?

An order search API receives a request like this:

```text
GET /orders
    ?customerName=an
    &status=PAID
    &from=2026-01-01
    &to=2026-02-01
    &minTotal=500000
    &sort=createdAt
    &direction=desc
    &page=0
    &size=20
```

The user can omit any parameter. Depending on the combination, the `WHERE` clause must change. The Criteria API fits well because the application can conditionally add `Predicate` instances:

```java
List<Predicate> conditions = new ArrayList<>();

if (status != null) {
    conditions.add(cb.equal(root.get("status"), status));
}

if (minTotal != null) {
    conditions.add(
        cb.greaterThanOrEqualTo(root.get("totalAmount"), minTotal)
    );
}

cq.where(conditions.toArray(Predicate[]::new));
```

The advantage is not having to concatenate `" and ..."` text fragments and track parentheses for every expression.

### 1.1. Comparing the Options

| Query Approach | Strengths | Considerations |
|---|---|---|
| String-based JPQL/HQL | Concise for stable queries; easy to see full logic | Many dynamic criteria can make string concatenation complex |
| Criteria API | Builds queries via Java branches; reusable builders/predicates; supports static metamodel | Code is often verbose; query tree construction steps can be hard to read without helper methods |
| Spring Data Specifications | Encapsulates composable Criteria predicates | Requires Spring Data JPA; count queries, fetching, and pagination still must be understood |
| Derived query methods | Very short for simple criteria | Long method names, difficult to express complex expressions |
| Native SQL | Leverages vendor-specific features and optimizer hints | Reduces portability; result mapping, context synchronization, and security must be explicit |

Having two filter conditions does not automatically require Criteria. Choose the tool whose maintenance cost matches **how much the query varies**.

## 2. Entity Model Used Throughout the Lesson

Suppose a sales application has customers and orders. Illustrative SQL tables:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE INDEX idx_order_status_created
    ON purchase_order(status, created_at);
```

Java model using Jakarta Persistence:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED, ARCHIVED
}

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false, unique = true)
    private String email;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public String getEmail() { return email; }
}

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public LocalDateTime getCreatedAt() { return createdAt; }
}
```

In practice, classes can be placed in separate files, with `public enum` and `public class` following Java rules. The Criteria snippets in later sections assume an `EntityManager entityManager` managed with the proper lifecycle and transaction when needed.

### 2.1. Entity and Table Relationships

```mermaid
erDiagram
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    CUSTOMER {
        BIGINT id PK
        VARCHAR full_name
        VARCHAR email
    }
    PURCHASE_ORDER {
        BIGINT id PK
        BIGINT customer_id FK
        VARCHAR status
        DECIMAL total_amount
        TIMESTAMP created_at
    }
```

Criteria expresses `root.get("totalAmount")` using the **Java attribute name**, not the `total_amount` column name. Hibernate combines this with the mapping to determine the corresponding SQL column.

## 3. Core Components of the Criteria API

Types to know:

| Component | Responsibility |
|---|---|
| `CriteriaBuilder` | Factory for creating queries, predicates, expressions, operations, and aggregates |
| `CriteriaQuery<T>` | SELECT query tree with result type `T` |
| `Root<X>` | Root entity appearing in `FROM` |
| `Path<X>` | Path to a persistent attribute |
| `Expression<T>` | Typed value/expression usable in operations |
| `Predicate` | Boolean conditional expression |
| `Join<Z, X>` | Association join from entity `Z` to `X` |
| `Fetch<Z, X>` | Request to fetch an association, not necessarily a join for filtering |
| `Selection<T>` | Expression appearing in `SELECT` |
| `Order` | Ascending/descending `ORDER BY` specification |
| `Subquery<T>` | Nested query inside another query |
| `CriteriaUpdate<T>` | Bulk UPDATE via a Criteria tree |
| `CriteriaDelete<T>` | Bulk DELETE via a Criteria tree |
| `TypedQuery<T>` | Query capable of binding parameters and executing to return results of type `T` |

Look at the processing flow:

```mermaid
flowchart LR
    A["EntityManager"] --> B["CriteriaBuilder"]
    B --> C["CriteriaQuery / Root"]
    C --> D["Predicates, joins, selection, ordering"]
    D --> E["TypedQuery"]
    E --> F["Hibernate SQL translator + Dialect"]
    F --> G["Database"]
    G --> H["Entity / DTO / Tuple results"]
```

**The Criteria API builds an abstract query**, not an already-executed SQL statement. Calling `entityManager.createQuery(criteria)` creates the query object; calling `getResultList()`, `getSingleResult()`, or `executeUpdate()` executes it along the corresponding path.

## 4. Simple SELECT Queries with `CriteriaQuery`

Fetch orders by status:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> query =
        cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = query.from(PurchaseOrder.class);

query.select(order)
     .where(cb.equal(order.get("status"), OrderStatus.PAID));

TypedQuery<PurchaseOrder> typedQuery =
        entityManager.createQuery(query);

List<PurchaseOrder> orders = typedQuery.getResultList();
```

Steps:

1. Obtain `CriteriaBuilder` from `EntityManager`.
2. Create `CriteriaQuery<PurchaseOrder>`, specifying the result type.
3. Add the `PurchaseOrder` root in `FROM`.
4. Select the root and set the condition `status = PAID`.
5. Convert the Criteria tree into a `TypedQuery`.
6. Execute and receive managed entities in the current persistence context.

Illustrative equivalent SQL:

```sql
SELECT o.id, o.customer_id, o.status,
       o.total_amount, o.created_at
FROM purchase_order o
WHERE o.status = ?;
```

The final SQL depends on the dialect, mapping, fetch plan, and Hibernate version.

### 4.1. Attribute Paths `Path`

```java
Path<OrderStatus> status = order.get("status");
Path<BigDecimal> total = order.get("totalAmount");
```

The `get(String)` method accepts the **persistent attribute name in the entity**, not the SQL column name. Typos such as `"total_amount"` instead of `"totalAmount"` might only be detected when the query is built/compiled at runtime. The static metamodel covered later helps reduce this risk.

## 5. Types of Conditions with `CriteriaBuilder`

The Criteria API provides many operations.

### 5.1. Equality, Inequality, and NULL

```java
Predicate isPaid =
    cb.equal(order.get("status"), OrderStatus.PAID);

Predicate isNotCancelled =
    cb.notEqual(order.get("status"), OrderStatus.CANCELLED);

Predicate noCustomerName =
    cb.isNull(order.get("customer").get("fullName"));
```

The `isNull` example above primarily illustrates the API; the actual mapping requires customer and customer name to be non-null. You should not expect that query to yield valid results in the described schema.

**Do not use `cb.equal(path, null)` as a substitute for `IS NULL`** when you want intentional null semantics. SQL `= NULL` is not equivalent to `IS NULL`. Use `cb.isNull(path)` or `cb.isNotNull(path)`.

### 5.2. Numeric and Date/Time Comparisons

```java
Predicate minTotal = cb.greaterThanOrEqualTo(
    order.<BigDecimal>get("totalAmount"),
    new BigDecimal("500000")
);

Predicate beforeDate = cb.lessThan(
    order.<LocalDateTime>get("createdAt"),
    LocalDateTime.of(2026, 2, 1, 0, 0)
);
```

You can use `lessThanOrEqualTo`, `greaterThan`, and `between` depending on business rules. Pay attention to the inclusivity of time boundaries.

### 5.3. Combining AND, OR, and NOT

```java
Predicate paid = cb.equal(
    order.get("status"), OrderStatus.PAID
);

Predicate shipped = cb.equal(
    order.get("status"), OrderStatus.SHIPPED
);

Predicate activeStatus = cb.or(paid, shipped);

Predicate expensive = cb.greaterThan(
    order.<BigDecimal>get("totalAmount"),
    new BigDecimal("1000000")
);

query.where(cb.and(activeStatus, expensive));
```

Meaning:

```text
(status = PAID OR status = SHIPPED)
AND totalAmount > 1000000
```

Use `cb.and`/`cb.or` structuring to express logical precedence instead of concatenating strings and worrying about parentheses.

### 5.4. `conjunction()` and `disjunction()`

- `cb.conjunction()` is a predicate that evaluates to true when it has no child conditions, useful for starting a dynamic `AND` chain.
- `cb.disjunction()` is a predicate that evaluates to false when it has no child conditions, useful for a dynamic `OR` branch where the empty case should match nothing.

Example:

```java
Predicate all = cb.conjunction();

if (status != null) {
    all = cb.and(all, cb.equal(order.get("status"), status));
}

if (minTotal != null) {
    all = cb.and(
        all,
        cb.greaterThanOrEqualTo(
            order.<BigDecimal>get("totalAmount"),
            minTotal
        )
    );
}
```

With many filters, using a `List<Predicate>` is usually easier to read and test than deeply nesting `cb.and`.

## 6. Building Dynamic Queries from Optional Filters

Suppose the request has already been parsed/validated into a Java type:

```java
public record OrderSearch(
    Long customerId,
    String customerName,
    OrderStatus status,
    BigDecimal minTotal,
    BigDecimal maxTotal,
    LocalDateTime fromInclusive,
    LocalDateTime toExclusive
) {}
```

You can write a search method:

```java
public List<PurchaseOrder> search(
        EntityManager em,
        OrderSearch filter,
        int page,
        int size) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<PurchaseOrder> cq =
        cb.createQuery(PurchaseOrder.class);

    Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
    List<Predicate> predicates = new ArrayList<>();

    if (filter.customerId() != null) {
        predicates.add(cb.equal(
            order.get("customer").get("id"),
            filter.customerId()
        ));
    }

    if (filter.status() != null) {
        predicates.add(cb.equal(
            order.get("status"),
            filter.status()
        ));
    }

    if (filter.minTotal() != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            order.<BigDecimal>get("totalAmount"),
            filter.minTotal()
        ));
    }

    if (filter.maxTotal() != null) {
        predicates.add(cb.lessThanOrEqualTo(
            order.<BigDecimal>get("totalAmount"),
            filter.maxTotal()
        ));
    }

    if (filter.fromInclusive() != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            order.<LocalDateTime>get("createdAt"),
            filter.fromInclusive()
        ));
    }

    if (filter.toExclusive() != null) {
        predicates.add(cb.lessThan(
            order.<LocalDateTime>get("createdAt"),
            filter.toExclusive()
        ));
    }

    if (filter.customerName() != null
            && !filter.customerName().isBlank()) {
        Join<PurchaseOrder, Customer> customer =
            order.join("customer", JoinType.INNER);

        String pattern = "%" +
            escapeLike(filter.customerName().toLowerCase(Locale.ROOT))
            + "%";

        predicates.add(cb.like(
            cb.lower(customer.get("fullName")),
            pattern,
            '!'
        ));
    }

    cq.select(order)
      .where(predicates.toArray(Predicate[]::new))
      .orderBy(
          cb.desc(order.get("createdAt")),
          cb.desc(order.get("id"))
      );

    int safeSize = Math.min(Math.max(size, 1), 100);
    int safePage = Math.max(page, 0);
    long first = (long) safePage * safeSize;

    if (first > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Page offset too large");
    }

    return em.createQuery(cq)
             .setFirstResult((int) first)
             .setMaxResults(safeSize)
             .getResultList();
}

private static String escapeLike(String value) {
    return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}
```

Related imports:

```java
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Predicate;
import java.util.ArrayList;
import java.util.Locale;
```

Notes on the example:

- Predicates are only added when the filter is provided.
- The `status` value is a valid enum, not concatenated into HQL text.
- `toExclusive` is an exclusive upper bound; suitable for `[from, to)` time intervals.
- Using `Locale.ROOT` makes Java-side lowercasing consistent instead of depending on the user's locale.
- `escapeLike` prevents `%` and `_` characters from the input from acting as unintended wildcards; `'!'` is the escape character used with `CriteriaBuilder.like`.
- Adding `id` as a tie-breaker in sorting makes pagination order deterministic.
- Caps page size and checks for overflow instead of allowing uncontrolled large offsets.
- The code does nothing with `customerName` when absent, avoiding unnecessary joins.

**This is an example of building a dynamic query, not a complete service.** A real-world application also needs validation for `minTotal <= maxTotal`, timezones, data access permissions, and error handling.

### 6.1. Why Use Half-Open Time Intervals?

If you want to filter orders from January 1st through the end of January 31st, instead of using `23:59:59.999` whose precision may differ in the database, convert to:

```java
LocalDateTime fromInclusive =
    LocalDate.of(2026, 1, 1).atStartOfDay();

LocalDateTime toExclusive =
    LocalDate.of(2026, 2, 1).atStartOfDay();
```

Then use `createdAt >= from` and `createdAt < to`. This approach is usually easier to reason about when fields have microsecond/nanosecond precision or when the database rounds timestamps.

If data is stored timezone-aware, request values must be normalized to a consistent timezone/instant before applying the filter.

## 7. How Does `where` Behave When There Are No Filters?

If `predicates` is empty:

```java
cq.where(predicates.toArray(Predicate[]::new));
```

According to the Criteria API, calling `where` with an empty predicate set removes previous restrictions. On a newly created query, it corresponds to not restricting rows via `WHERE`.

Therefore, you must understand the business requirements:

- A public search API might not be allowed to return **every** order when the user leaves all filters blank.
- An admin page might allow returning the first page of all orders, provided pagination and authorization are enforced.
- In a multi-tenant system, the tenant predicate must be applied regardless of whether the input has filters.

Do not rely solely on client-supplied filters for authorization. For example:

```java
predicates.add(cb.equal(
    order.get("customer").get("tenantId"),
    currentTenantId
));
```

The line above assumes the Customer entity has a mapped `tenantId` attribute if the application is designed for multi-tenancy. **This is a rule that must be enforced on the server**, not merely added when the client sends a tenantId.

## 8. ParameterExpression and Parameter Binding

The Criteria API allows using literals or `ParameterExpression<T>`. For queries whose structure you want to conceptualize as reusable or where parameters should be passed explicitly, parameter objects make types explicit:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

ParameterExpression<OrderStatus> statusParam =
    cb.parameter(OrderStatus.class, "status");

cq.select(order)
  .where(cb.equal(order.get("status"), statusParam));

List<PurchaseOrder> results =
    entityManager.createQuery(cq)
                 .setParameter("status", OrderStatus.PAID)
                 .getResultList();
```

Benefits:

- No need to embed request values directly into HQL/SQL text.
- Parameter types are explicitly declared.
- Separates query structure from execution data.
- Reduces value-related injection risks when bound properly.

However, **the Criteria API does not automatically protect against all forms of injection or misuse**. If you allow clients to directly specify field/function names or SQL fragments used by the application to build the tree, you still need whitelisting and authorization checks.

### 8.1. Can a CriteriaQuery Be Reused Across Requests?

Do not treat a `CriteriaQuery`/`Root`/`Predicate` as a thread-safe mutable template to share application-wide. The simplest approach is to construct a new query per request/operation, using pure helpers to create predicates.

`CriteriaBuilder` can be obtained from EntityManager/EntityManagerFactory via the respective API; however, do not share an `EntityManager` across threads. The safe boundary remains the transaction/persistence context managed by the framework.

## 9. Joining Associations with Criteria

To search orders by customer name, you must access the `PurchaseOrder.customer` association.

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(order)
  .where(cb.like(
      cb.lower(customer.get("fullName")),
      "%an%"
  ));

List<PurchaseOrder> results =
    entityManager.createQuery(cq).getResultList();
```

Conceptual SQL:

```sql
SELECT o.*
FROM purchase_order o
JOIN customer c ON c.id = o.customer_id
WHERE LOWER(c.full_name) LIKE '%an%';
```

Here `Join<PurchaseOrder, Customer>` represents the association from order to customer. When accessed via the mapping, Hibernate determines the join condition from the foreign key; the application does not need to concatenate `o.customer_id = c.id` as a string.

### 9.1. Inner Join vs. Left Join

`JoinType.INNER` requires a matching association; `JoinType.LEFT` can retain the root even when the association does not exist.

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);
```

However, if you subsequently place a condition in `WHERE` like:

```java
cq.where(cb.equal(customer.get("fullName"), "An"));
```

then roots without a customer will be excluded because the predicate does not match the NULL produced by the outer join. In many cases, `LEFT JOIN` combined with `WHERE` effectively produces inner-join-like results for conditions on the right-hand table.

### 9.2. `join.on(...)` vs. `where(...)`

If you want to keep the root and only restrict which joined association rows match, use `on` where appropriate:

```java
Join<Customer, PurchaseOrder> orders =
    customerRoot.join("orders", JoinType.LEFT);

orders.on(
    cb.equal(orders.get("status"), OrderStatus.PAID)
);
```

Example counting PAID orders for every customer, including customers with no paid orders:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<Customer> c = cq.from(Customer.class);
Join<Customer, PurchaseOrder> paidOrders =
    c.join("orders", JoinType.LEFT);

paidOrders.on(
    cb.equal(paidOrders.get("status"), OrderStatus.PAID)
);

cq.multiselect(
    c.get("id").alias("customerId"),
    cb.count(paidOrders.get("id")).alias("paidCount")
);
cq.groupBy(c.get("id"));
```

The `status = PAID` condition is in `ON`, so customers without a PAID order still appear with a count of 0. If you move that condition into `WHERE` without special handling, customers without matching orders can disappear.

## 10. Collection Joins and Root Duplication

If you query root `Customer` and join the `orders` collection:

```java
CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

Join<Customer, PurchaseOrder> order =
    customer.join("orders", JoinType.INNER);

cq.select(customer)
  .where(cb.equal(order.get("status"), OrderStatus.PAID));
```

A customer with three PAID orders can produce three SQL rows in the join. Depending on the query and Hibernate version, duplicate root results may be handled according to different rules.

When you want each customer once in the logical result:

```java
cq.select(customer).distinct(true);
```

However, `distinct(true)` does not eliminate the cost of the join and SQL rows prior to deduplication. If you only need to know whether a customer has a PAID order, an `EXISTS` subquery can express this better and avoid multiplying root rows.

### 10.1. Avoid Accidentally Creating Duplicate Joins

If filter helpers each call `root.join("orders")` without coordinating, the query can end up with multiple joins to the same collection, creating an unintended row multiplication.

When multiple predicates depend on the same association, you can create the join once and pass the `Join` to helpers or use an appropriate join-management helper. Do not assume all duplicate joins will automatically be eliminated by Hibernate.

## 11. `fetch(...)` vs. `join(...)`

`join` builds an association for filtering/grouping/sorting. `fetch` requests that association data be loaded along with the root as part of the fetch plan.

Example fetching orders with their customers to build DTOs from managed entities:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

order.fetch("customer", JoinType.INNER);

cq.select(order)
  .where(cb.equal(order.get("status"), OrderStatus.PAID));

List<PurchaseOrder> orders =
    entityManager.createQuery(cq).getResultList();
```

The `Fetch` API is not a `Join` for accessing attributes in `WHERE`. Do not cast `Fetch` to `Join` just because a provider happens to allow it. If you need both filtering and fetching, design the query with explicit joins and fetches, or use an `EntityGraph` for the fetch plan and a join for the predicate.

### 11.1. To-One Fetching vs. Collection Fetching Have Different Costs

Fetching `order.customer` is to-one and normally does not multiply root rows by relationship cardinality. Fetching `customer.orders` is to-many and can multiply SQL rows.

```java
Root<Customer> customer = cq.from(Customer.class);
customer.fetch("orders", JoinType.LEFT);
cq.select(customer).distinct(true);
```

If a customer has 100 orders, the SQL join can return 100 rows for a single root. With multiple fetched collections, row counts can grow by the product of cardinalities.

### 11.2. Pagination with Collection Fetching Requires Special Care

```java
cq.select(customer);
customer.fetch("orders", JoinType.LEFT);

List<Customer> page =
    entityManager.createQuery(cq)
                 .setMaxResults(20)
                 .getResultList();
```

You need to check the Hibernate version, Dialect, and actual SQL. Paginating roots alongside a collection fetch join can cause problems: SQL rows do not correspond 1-to-1 to root rows, so the provider might have to process pagination in memory or use version/DBMS-specific mechanisms.

A common approach is to **fetch the page of root IDs first, then fetch associations for that group of IDs**. For very large collections, query/paginate children separately rather than eager-fetching everything.

## 12. Safe Sorting with `orderBy`

```java
cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);
```

You can toggle `asc`/`desc` based on the request, but do not let arbitrary input become a property name:

```java
String requestedSort = request.sort();
Path<?> field = order.get(requestedSort); // Do not use indiscriminately.
```

Even though this is not raw SQL string concatenation, a user could still request a nonexistent field, an unexpected association, or an expensive column. Whitelist allowed sort fields.

```java
String sortField = switch (requestedSort) {
    case "total" -> "totalAmount";
    case "created" -> "createdAt";
    case "id" -> "id";
    default -> "createdAt";
};

Expression<?> sortExpression = order.get(sortField);

jakarta.persistence.criteria.Order direction =
    descending
        ? cb.desc(sortExpression)
        : cb.asc(sortExpression);

cq.orderBy(direction, cb.desc(order.get("id")));
```

Beyond whitelisting, define the semantics for sorting NULLs and collation. DBMSs can order NULLs differently unless specified; in standard Criteria, some advanced options may require provider APIs or a `CASE` expression.

## 13. SELECT a Single Attribute Instead of an Entity

If you only need IDs, there is no need to load entities:

```java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

cq.select(order.get("id"));

List<Long> ids =
    entityManager.createQuery(cq).getResultList();
```

Scalar projections typically do not create full managed `PurchaseOrder` instances. This is useful for reports or for retrieving IDs before fetching details.

Do not use `CriteriaQuery<PurchaseOrder>` if `SELECT` only returns `Long`; the query type and selection must be compatible.

## 14. `Tuple` and Multiple Result Columns

`Tuple` fits when a query needs several fields without creating a dedicated DTO yet:

```java
import jakarta.persistence.Tuple;

CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

cq.multiselect(
    order.get("id").alias("id"),
    order.get("totalAmount").alias("amount"),
    order.get("createdAt").alias("createdAt")
);

List<Tuple> rows = entityManager.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long id = row.get("id", Long.class);
    BigDecimal amount = row.get("amount", BigDecimal.class);
    LocalDateTime createdAt =
        row.get("createdAt", LocalDateTime.class);
}
```

Aliases make accessing results clearer than `row[0]`/`row[1]`. However, aliases are strings and can drift during refactoring; a DTO with an explicit constructor is usually better for long-lived APIs.

## 15. DTO Projection with `cb.construct`

An order list endpoint only needs ID, total amount, and customer name. There is no need to build an entire entity graph.

Define the DTO:

```java
public record OrderRow(
    Long id,
    BigDecimal totalAmount,
    String customerName
) {}
```

Criteria:

```java
CriteriaQuery<OrderRow> cq =
    cb.createQuery(OrderRow.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(cb.construct(
    OrderRow.class,
    order.get("id"),
    order.get("totalAmount"),
    customer.get("fullName")
));

List<OrderRow> rows =
    entityManager.createQuery(cq).getResultList();
```

`cb.construct` requires the types/order of the expressions to match an accessible constructor on the DTO. Hibernate materializes the corresponding results; the DTO does not become a managed entity.

### 15.1. How Does a DTO Differ from an Entity Fetch?

| Criterion | Entity Result | DTO/Record Result |
|---|---|---|
| Managed by persistence context | Yes, when it is a managed entity | No |
| Dirty checking on returned object | Yes, for managed entities | No |
| Can lazy-load associations | Possible | Not automatic like an entity |
| Selects exact needed columns | Depends on query/fetch plan | Can be explicit via projection |
| Suitable for read APIs | Requires care with lazy/serialization | Usually provides a clear data contract |
| Suitable for modifying entity then flushing | Yes | No |

You do not need to avoid entities everywhere. However, if a use case only reads a few columns for display, projection can reduce overhead and make responses more predictable.

## 16. Aggregates: `count`, `sum`, `avg`, `groupBy`, `having`

Count all paid orders:

```java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

cq.select(cb.count(order))
  .where(cb.equal(order.get("status"), OrderStatus.PAID));

Long count =
    entityManager.createQuery(cq).getSingleResult();
```

`count` returns a `Long` per Jakarta Persistence. For total amount, use a `BigDecimal` expression:

```java
CriteriaQuery<BigDecimal> cq =
    cb.createQuery(BigDecimal.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

cq.select(cb.sum(order.<BigDecimal>get("totalAmount")));

BigDecimal sum = entityManager.createQuery(cq)
    .getSingleResult();
```

If no rows are summed, SQL `SUM` can return `NULL`. If the API wants 0, use `cb.coalesce` or explicitly handle the null result.

### 16.1. Group By Customer

DTO:

```java
public record CustomerSales(
    Long customerId,
    String customerName,
    BigDecimal revenue,
    Long orderCount
) {}
```

Query:

```java
CriteriaQuery<CustomerSales> cq =
    cb.createQuery(CustomerSales.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

Expression<BigDecimal> revenue =
    cb.sum(order.<BigDecimal>get("totalAmount"));

Expression<Long> orderCount = cb.count(order.get("id"));

cq.select(cb.construct(
    CustomerSales.class,
    customer.get("id"),
    customer.get("fullName"),
    revenue,
    orderCount
));

cq.where(cb.equal(order.get("status"), OrderStatus.PAID));

cq.groupBy(
    customer.get("id"),
    customer.get("fullName")
);

cq.having(cb.greaterThan(
    revenue,
    new BigDecimal("10000000")
));

cq.orderBy(cb.desc(revenue));

List<CustomerSales> sales =
    entityManager.createQuery(cq).getResultList();
```

Distinguish clearly:

- `where` filters **before** grouping.
- `groupBy` forms groups by key.
- `having` filters **after** aggregation.
- `orderBy` determines the final order.

DBMSs have strict rules about which expressions may appear in SELECT/HAVING/ORDER BY alongside GROUP BY. Run on your target DBMS to verify the actual SQL.

## 17. Subqueries with `EXISTS`

Scenario: retrieve customers **who have at least one PAID order**. Instead of joining a collection and applying distinct, you can use a subquery:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

Subquery<Long> paidOrderExists = cq.subquery(Long.class);

Root<PurchaseOrder> subOrder =
    paidOrderExists.from(PurchaseOrder.class);

paidOrderExists.select(cb.literal(1L));

paidOrderExists.where(
    cb.equal(
        subOrder.get("customer").get("id"),
        customer.get("id")
    ),
    cb.equal(
        subOrder.get("status"),
        OrderStatus.PAID
    )
);

cq.select(customer)
  .where(cb.exists(paidOrderExists));

List<Customer> customers =
    entityManager.createQuery(cq).getResultList();
```

Logical SQL:

```sql
SELECT c.*
FROM customer c
WHERE EXISTS (
    SELECT 1
    FROM purchase_order o
    WHERE o.customer_id = c.id
      AND o.status = 'PAID'
);
```

The advantage is that `EXISTS` expresses an existence condition without forcing a result row per matching order before deduplicating roots.

### 17.1. When to Use `NOT EXISTS`?

Retrieve customers who have never had a PAID order:

```java
cq.where(cb.not(cb.exists(paidOrderExists)));
```

You can use `cb.not` or an equivalent negation API. With NULLs and outer joins, `NOT EXISTS` often expresses the intent more cleanly than a left join combined with complex `IS NULL` conditions. Still, you should inspect the execution plan on real data.

### 17.2. `correlate` Is Another Option for Correlated Subqueries

The Criteria API also has `subquery.correlate(...)` overloads to tie an outer query root/join to a subquery. This is useful when you want to write formal correlated expressions in the Criteria model.

For the simple example above, comparing `subOrder.customer.id` with `customer.id` already expresses the correlation. When writing complex subqueries, verify which root and join belong to which query; do not carry a `Predicate`/`Path` from a completely independent query into another.

## 18. `IN`, Filter Lists, and the Empty Case

Filtering multiple statuses:

```java
List<OrderStatus> statuses =
    List.of(OrderStatus.PAID, OrderStatus.SHIPPED);

Predicate allowed =
    order.get("status").in(statuses);
```

Or use `CriteriaBuilder.In` to add values one by one:

```java
CriteriaBuilder.In<OrderStatus> allowed =
    cb.in(order.<OrderStatus>get("status"));

for (OrderStatus value : statuses) {
    allowed.value(value);
}
```

Pay special attention to **empty lists**. Do not let an empty collection slip into `IN ()` and guess that Hibernate/Dialects will translate it identically across all versions. Decide the business rule upfront:

- Empty means **no filter**: skip the predicate.
- Empty means **no allowed statuses**: use `cb.disjunction()` to return no rows.
- Empty is invalid input: return a validation error.

Example:

```java
if (statuses == null) {
    // Do not apply filter.
} else if (statuses.isEmpty()) {
    predicates.add(cb.disjunction()); // Match no rows.
} else {
    predicates.add(order.get("status").in(statuses));
}
```

For very large lists, DBMSs may limit the number of bind parameters in `IN`; consider batching, temporary tables, or other strategies depending on the platform.

## 19. Pagination: Data Query and Count Query Must Be Separate

When returning a page of results along with `totalElements`, you usually need:

1. A query to fetch the page of data.
2. A `COUNT` query to compute the total matching records.

Example data query:

```java
CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);

dataQuery.select(dataRoot)
         .where(cb.equal(
             dataRoot.get("status"), OrderStatus.PAID
         ))
         .orderBy(
             cb.desc(dataRoot.get("createdAt")),
             cb.desc(dataRoot.get("id"))
         );

List<PurchaseOrder> page =
    entityManager.createQuery(dataQuery)
                 .setFirstResult(0)
                 .setMaxResults(20)
                 .getResultList();
```

Count query:

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot))
          .where(cb.equal(
              countRoot.get("status"), OrderStatus.PAID
          ));

Long total = entityManager.createQuery(countQuery)
    .getSingleResult();
```

### 19.1. Do Not Reuse `Root` or `Predicate` Across Two Independent Queries

A common mistake:

```java
Predicate p = cb.equal(dataRoot.get("status"), OrderStatus.PAID);

// Do not reuse p directly with countQuery that has a different countRoot!
countQuery.where(p);
```

A `Predicate`/`Path` is bound to the root/query structure in which it was created. Reusing it in another query can cause semantic/SQL table group or alias errors in Hibernate. Write a helper to **rebuild predicates against the new query's root**.

Example:

```java
static List<Predicate> statusPredicates(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        OrderStatus status) {

    List<Predicate> out = new ArrayList<>();

    if (status != null) {
        out.add(cb.equal(root.get("status"), status));
    }

    return out;
}
```

Call the helper once with `dataRoot` and once with `countRoot`.

### 19.2. Counting When a Query Has a To-Many Join

If the data query joins `customer.orders` or other to-many associations and one root produces multiple rows, `cb.count(root)` may count joined rows rather than unique roots.

When semantics require counting distinct roots:

```java
countQuery.select(
    cb.countDistinct(countRoot.get("id"))
);
```

However, never copy every fetch join into the count query. A fetch join in a count query is usually meaningless or causes an error because the owner root is not selected as an entity. Design the count query separately for its purpose with the same filter logic, without display fetch plans.

### 19.3. Counting with GROUP BY Is No Longer a Simple Long

If the data query groups by customer and has a `HAVING` clause, counting the total number of **groups** may require a different query or an appropriate subquery/wrapping. A plain `cb.count(root)` may not return the number of groups expected by the API.

Do not assume every `CriteriaQuery` can be turned into a count query simply by swapping `select`.

## 20. Offset Pagination and Keyset Pagination

`setFirstResult`/`setMaxResults` is the traditional way to paginate:

```java
typedQuery.setFirstResult(page * size);
typedQuery.setMaxResults(size);
```

At large offsets, the database may have to skip many rows, making the query slow. Keyset pagination (seek method) can be well suited for lists with a stable sort key.

Example ordering by `createdAt DESC, id DESC` and fetching the next page after the key pair `(lastCreatedAt, lastId)`:

```java
Predicate older = cb.lessThan(
    order.<LocalDateTime>get("createdAt"),
    lastCreatedAt
);

Predicate sameTimeSmallerId = cb.and(
    cb.equal(order.get("createdAt"), lastCreatedAt),
    cb.lessThan(order.<Long>get("id"), lastId)
);

cq.where(cb.or(older, sameTimeSmallerId));

cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);

List<PurchaseOrder> next =
    entityManager.createQuery(cq)
                 .setMaxResults(20)
                 .getResultList();
```

If there are additional filters for status, tenant, or customer, combine them with `cb.and(...)` alongside the seek predicate. The `where` call above only illustrates the seek portion; calling `where` again on the same query replaces previously built restrictions.

Keyset pagination requires a stable sort order and explicit handling of duplicate sort keys. It does not support jumping directly to page 100 like offset pagination, but it is often far more optimal for large feeds.

## 21. `CriteriaUpdate`: Bulk UPDATE via Criteria

Beyond SELECT, JPA has `CriteriaUpdate<T>` to perform bulk updates directly in the database:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> order = update.from(PurchaseOrder.class);

update.set("status", OrderStatus.ARCHIVED)
      .where(
          cb.equal(order.get("status"), OrderStatus.CANCELLED),
          cb.lessThan(
              order.<LocalDateTime>get("createdAt"),
              cutoff
          )
      );

int affected =
    entityManager.createQuery(update).executeUpdate();
```

The `cutoff` variable is a `LocalDateTime` threshold computed/validated in the service.

Conceptual SQL:

```sql
UPDATE purchase_order
SET status = 'ARCHIVED'
WHERE status = 'CANCELLED'
  AND created_at < ?;
```

### 21.1. Bulk Update Differs from Modifying Managed Entities

`CriteriaUpdate` is **bulk DML**. It does not go through per-entity dirty checking like calling a setter on an object and flushing. Consequences:

- Already-loaded managed entities can become **stale**.
- Per-entity lifecycle callbacks are not executed as they are in regular entity updates.
- Do not assume `@Version` is checked/incremented per row like a managed entity update.
- Cascade/relationship semantics do not behave like operations on entities.
- Updating many rows directly can bypass business rules located in setters/domain methods.

For example, if a `PurchaseOrder` is already in the persistence context with `status = CANCELLED`, after the bulk update the Java object may still hold `CANCELLED` even though the database has changed to `ARCHIVED`.

When necessary, `flush` pending state before the bulk operation, then `clear`/`refresh` appropriately afterward. Remember that `clear` detaches all managed entities and can discard unflushed pending changes; control the transaction carefully.

### 21.2. Optimistic Locking Considerations

If the table uses `@Version`, do not treat `CriteriaUpdate` as a drop-in replacement for updating managed entities when business logic requires checking the expected version. A bulk update must explicitly include the version condition and increment logic if it needs to preserve the same protocol, or else use normal entity operations. Also check that the `affected` row count matches expectations.

## 22. `CriteriaDelete`: Bulk DELETE

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> order = delete.from(PurchaseOrder.class);

delete.where(
    cb.equal(order.get("status"), OrderStatus.ARCHIVED),
    cb.lessThan(
        order.<LocalDateTime>get("createdAt"),
        cutoff
    )
);

int deletedRows =
    entityManager.createQuery(delete).executeUpdate();
```

Key points:

- Bulk delete executes DML directly.
- Does not automatically run cascade remove/orphanRemoval or per-entity lifecycle callbacks as `entityManager.remove` does on each object.
- Database foreign keys still apply; you may need a plan to delete children first or use DB-level cascade if the schema is designed that way.
- The persistence context may still hold instances deleted in the database and require appropriate synchronization/clearing.
- Must run inside a properly scoped write transaction.

If the system uses soft delete or auditing, do not use `CriteriaDelete` carelessly and lose data outside the designed workflow.

## 23. Criteria API and Type-Safe Static Metamodel

Using `root.get("createdAt")` has a drawback: the attribute name is a string, so renaming the Java field while forgetting to update the string can cause runtime errors.

Jakarta Persistence provides a **static metamodel** generated via annotation processing. For the `PurchaseOrder` entity, the processor can generate a class similar to:

```java
@StaticMetamodel(PurchaseOrder.class)
public abstract class PurchaseOrder_ {
    public static volatile SingularAttribute<PurchaseOrder, Long> id;
    public static volatile SingularAttribute<
        PurchaseOrder, OrderStatus> status;
    public static volatile SingularAttribute<
        PurchaseOrder, BigDecimal> totalAmount;
    public static volatile SingularAttribute<
        PurchaseOrder, LocalDateTime> createdAt;
}
```

This illustrates the structure of the generated class, **not a file to write by hand**. The processor generates code based on entity mappings.

Query using the metamodel:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Predicate paid = cb.equal(
    order.get(PurchaseOrder_.status),
    OrderStatus.PAID
);

cq.where(paid)
  .orderBy(cb.desc(order.get(PurchaseOrder_.createdAt)));
```

Benefits:

- IDE autocomplete support.
- Many rename/type errors are caught at compile time.
- Reduces magic strings in queries.
- Clearer generic types for paths.

### 23.1. Processor Configuration Must Match the Namespace

With Jakarta Persistence, the metamodel processor must be compatible with `jakarta.persistence.*` rather than legacy projects still using `javax.persistence.*`. Hibernate provides corresponding annotation processors per version; artifact/plugin names can vary across series, so check the official documentation for the **Hibernate version you are running**.

Do not mix legacy Hibernate/JPA `javax.persistence` source code with modern `jakarta.persistence` dependencies and assume annotation processing will work.

### 23.2. The Metamodel Does Not Automatically Make Queries Faster

The static metamodel provides compile-time safety and maintainability. It **does not change the nature of the SQL**, the execution plan, or the number of rows processed by the database. Two queries with identical logic—one using string paths, the other using `PurchaseOrder_.status`—generally produce equivalent SQL.

## 24. Reusing Predicates Without Binding to the Wrong Query

For multiple search screens, separate **filter construction** from the **`CriteriaQuery` instance**.

Helper example:

```java
static List<Predicate> buildOrderFilters(
        CriteriaBuilder cb,
        Root<PurchaseOrder> order,
        OrderSearch filter) {

    List<Predicate> conditions = new ArrayList<>();

    if (filter.status() != null) {
        conditions.add(cb.equal(
            order.get("status"), filter.status()
        ));
    }

    if (filter.minTotal() != null) {
        conditions.add(cb.greaterThanOrEqualTo(
            order.<BigDecimal>get("totalAmount"),
            filter.minTotal()
        ));
    }

    if (filter.toExclusive() != null) {
        conditions.add(cb.lessThan(
            order.<LocalDateTime>get("createdAt"),
            filter.toExclusive()
        ));
    }

    return conditions;
}
```

When building the data query:

```java
List<Predicate> dataFilters =
    buildOrderFilters(cb, dataRoot, filter);
dataQuery.where(dataFilters.toArray(Predicate[]::new));
```

When building the count query:

```java
List<Predicate> countFilters =
    buildOrderFilters(cb, countRoot, filter);
countQuery.where(countFilters.toArray(Predicate[]::new));
```

Each invocation creates **fresh predicates bound to the new root**. This is how you reuse logic without sharing query-dependent Criteria objects.

### 24.1. Builder Helpers Should Not Accidentally Add Joins/Fetches

If a single helper both adds predicates and performs collection `fetch` or `orderBy`, reusing it for the count query can cause errors or incorrect counts. Separate responsibilities:

- Filter builder: creates predicates and joins needed for filtering.
- Data query builder: selection, fetch plan, sorting, pagination.
- Count query builder: aggregate count, no collection fetching.
- Projection builder: DTO fields.
- Authorization/tenant guard: mandatory conditions on every access path.

Do not try to build one all-purpose function controlling every query via a dozen Boolean flags.

## 25. Spring Data JPA Specification

If the application uses Spring Data JPA, the `Specification<T>` interface provides a convenient abstraction over the Criteria API.

Example:

```java
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecs {

    private OrderSpecs() {}

    public static Specification<PurchaseOrder> hasStatus(
            OrderStatus status) {

        return (root, query, cb) ->
            status == null
                ? cb.conjunction()
                : cb.equal(root.get("status"), status);
    }

    public static Specification<PurchaseOrder> minTotal(
            BigDecimal amount) {

        return (root, query, cb) ->
            amount == null
                ? cb.conjunction()
                : cb.greaterThanOrEqualTo(
                    root.get("totalAmount"),
                    amount
                );
    }
}
```

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {
}
```

Usage:

```java
Specification<PurchaseOrder> spec =
    Specification.where(OrderSpecs.hasStatus(OrderStatus.PAID))
                 .and(OrderSpecs.minTotal(new BigDecimal("500000")));

Page<PurchaseOrder> page =
    repository.findAll(spec, pageable);
```

Utility APIs like `Specification.where(...)` and chaining methods can change or be deprecated across Spring Data versions; use the syntax for your actual version. This is a **Spring Data API**, not part of the Jakarta Persistence standard.

### 25.1. Count Queries and Fetches in Specifications

Spring Data can generate a count query for pagination. If a Specification unconditionally adds a collection fetch join:

```java
root.fetch("orders", JoinType.LEFT);
```

it can break the count query because the count query does not select the owner as an entity or because the join multiplies rows. Separate the fetch plan from filters, choose an API supporting a separate count specification if your version provides one, or write a custom repository query.

Do not work around this by casting `Fetch` to `Join` and relying on provider-specific behavior when clearer API options exist.

## 26. Criteria API vs. Dynamic HQL: Which Should You Choose?

Criteria shines at **assembling queries** from Java expressions. HQL, on the other hand, often reads like a complete query.

Short HQL example:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
```

This is less code than the equivalent Criteria. If a use case only has a few stable queries, HQL can be easier to maintain.

When there are 15 optional filters, multiple conditional branches, permission-driven queries, or user-configured search criteria, Criteria/Specifications have the edge.

A middle-ground option is maintaining pre-designed HQL templates, selecting a template based on the request variant and binding parameters. You do not have to use Criteria for every SELECT statement.

## 27. How Type-Safe Is the Criteria API Really?

The phrase *type-safe query construction* easily creates the impression that the compiler catches every mistake upfront.

In reality, there are multiple levels:

- `CriteriaQuery<OrderRow>` expresses the desired result type.
- `Root<PurchaseOrder>` informs the compiler of the root entity.
- `Path<BigDecimal>` helps keep comparisons/aggregates properly typed.
- Static metamodel `PurchaseOrder_.totalAmount` reduces property-name typos.
- Using `get("totalAmount")` still relies on a string field name, so errors may only appear at runtime.
- `cb.construct(...)` can fail if constructor/argument types are incompatible.
- An expression/function can be accepted by Hibernate yet rejected by the database due to Dialect/SQL capabilities.

Therefore, **type safety does not replace integration tests**. It helps enforce some checks at compile time, rather than guaranteeing every query is proven correct.

## 28. The Criteria API Does Not Eliminate Performance Risks

Criteria only changes how a query is *written*. It does not automatically optimize joins, aggregates, subqueries, or fetches.

Risks to check:

1. **N+1**: the root query returns LAZY entities, and then a mapper reads each entity's associations.
2. **Join multiplication**: fetching multiple collections causes SQL to return many times more rows than roots.
3. **Slow count queries**: `COUNT(*)` may scan many rows/index entries even though it returns a single value.
4. **Large offsets**: the database has to skip many rows.
5. **Lower/LIKE searches**: `lower(column)` or leading wildcards can make normal indexes hard to use.
6. **Overly broad dynamic ORs**: many `OR` conditions can degrade optimizer choices.
7. **Correlated subqueries**: can cause repeated work depending on the DBMS and execution plan.
8. **Unnecessary fetching**: loading large entity graphs when the API only returns a few fields.
9. **Missing tenant/authorization filters**: a serious security issue, not merely a performance one.
10. **Incorrect Criteria construction loops**: creating duplicate joins or overwriting `where`/`orderBy` multiple times.

What to observe:

- Number of SQL statements executed.
- SQL generated by Hibernate.
- Rows returned and rows processed by the database.
- ResultSet/DTO size.
- Execution plans and indexes.
- Per-request latency, especially p95.
- Cache, flush, and transaction state.

Do not assume a Criteria query is better than HQL simply because it is constructed in Java.

## 29. Criteria, Flush, and Transactions

Criteria SELECTs normally run inside the current persistence context, and flush behavior depends on the flush mode. For example:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 9001L);

// Suppose the entity has a domain method changing status.
order.markPaid();

// A CriteriaQuery counting PAID orders.
Long count = entityManager.createQuery(countQuery)
    .getSingleResult();
```

If Hibernate uses flush mode `AUTO` and the query touches a table with pending changes, Hibernate may flush before the query to satisfy required semantics. With `COMMIT`, the effect of unflushed state on the query can differ.

Important points:

- The Criteria API does not eliminate dirty checking.
- `getResultList()` does not mean the transaction has committed.
- `CriteriaUpdate`/`CriteriaDelete` can leave managed state stale.
- `EntityManager` must not be used concurrently across threads.
- Transaction isolation and locking remain governed by the DBMS/transaction manager.

When business logic depends on a query seeing recently modified state, define the flush boundary explicitly; do not blame Criteria when results differ due to unsynchronized SQL.

## 30. Testing Dynamic Criteria Queries

A good integration test must cover filter combinations, not just a single "all parameters provided" case.

Example fixture:

| ID | Customer | Status | Total | Created |
|---|---|---|---:|---|
| 1 | An | PAID | 500.000 | 2026-01-05 |
| 2 | Bình | NEW | 300.000 | 2026-01-10 |
| 3 | An | SHIPPED | 900.000 | 2026-01-12 |
| 4 | Cường | PAID | 1.200.000 | 2026-02-01 |

Tests should cover:

- No filters: returns a valid, bounded page.
- Status only.
- One of min/max total.
- Half-open time intervals and boundaries.
- Customer name containing `%`, `_`, and escape char `!`.
- Two `OR` predicates combined with `AND`.
- To-one join not unexpectedly dropping roots.
- To-many join with appropriate `distinct` or `exists`.
- Page offset and sort tie-breaker.
- Count query sharing the same filter logic.
- Empty `IN` list per business rules.
- NULL semantics.
- DTO constructor/type mapping.
- Bulk update/delete and stale managed entities.
- Mandatory tenant/authorization permissions.

### 30.1. Integration Testing on the Target DBMS

Do not only test builder methods with mocks and conclude the query works. Hibernate still has to translate the Criteria tree to SQL and the DBMS has to execute it.

For specific features like custom functions, tuple comparisons, JSON, or complex pagination, test against the same DBMS family/version used in production—for instance via Testcontainers. H2 can help for simple tests, but it does not prove compatibility with every production SQL Dialect.

### 30.2. Observing SQL and Row Counts

Enable SQL logging or instrumentation in the test environment:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.generate_statistics=true
```

You can use `Statistics` or a JDBC proxy to count statements. However, statement count does not reflect the full cost; inspect rows scanned/returned and execution plans when optimizing large queries.

## 31. Practice Exercise A — Optional Order Filters

**Requirement:** Write a method returning orders matching these filters:

- Optional `status`.
- Optional `minTotal`.
- Optional `fromInclusive` and `toExclusive`.
- Sorted by `createdAt DESC, id DESC`.
- Return at most 50 orders per page.

Code skeleton:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

List<Predicate> p = new ArrayList<>();

// TODO: add predicates for each filter.

cq.select(root)
  .where(p.toArray(Predicate[]::new))
  .orderBy(
      cb.desc(root.get("createdAt")),
      cb.desc(root.get("id"))
  );
```

**Solution hint:** Use `cb.equal` for status, `cb.greaterThanOrEqualTo` for minimum total and start timestamp, and `cb.lessThan` for end timestamp. Only add conditions when values are non-null. Apply `setFirstResult`/`setMaxResults` after validating page/size.

**Extension question:** If the user sends `minTotal > maxTotal`, should you return a query with no results or a validation error? Choose an explicit API contract instead of silently running a nonsensical query.

## 32. Practice Exercise B — Finding Customers with PAID Orders

**Requirement:** Return each customer exactly once if the customer has at least one PAID order.

Two approaches:

1. Join `Customer.orders`, filter status, then apply `distinct(true)`.
2. Use an `EXISTS` subquery.

**Questions:**

- Why can a to-many join produce multiple SQL rows for a single customer?
- Does `distinct(true)` reduce the join work done prior to deduplication?
- When does `EXISTS` express business intent more clearly?
- If you need both customer name and PAID order count, should you use `groupBy`/`count`?

**Solution hint:** Use `EXISTS` when you only need an existence check; use aggregate `COUNT` when you need a count. If you need both the root entity and its child collection, choose a separate fetch plan and evaluate cardinality.

## 33. Practice Exercise C — Result Page and Total Count

Suppose the API returns:

```json
{
  "page": 0,
  "size": 20,
  "totalElements": 137,
  "items": []
}
```

**Requirement:** Write two `CriteriaQuery` instances: one to fetch the page of orders, one to compute the total using the same filters.

**Questions:**

1. Can the same `Root` be used across both queries?
2. Why should you not fetch collections in the count query?
3. When the data query joins a to-many association, how can `count(root)` be wrong?
4. How do you keep filters consistent?

**Solution hint:** Create a separate root per query. Call a helper to build fresh `Predicate` instances for each root. Use `countDistinct(id)` in the count query when semantics require counting unique roots and a to-many join can multiply rows.

## 34. Practice Exercise D — Executing a Bulk Update

**Requirement:** Transition `CANCELLED` orders created before `cutoff` to `ARCHIVED`.

Using:

```java
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root =
    update.from(PurchaseOrder.class);

update.set("status", OrderStatus.ARCHIVED);
update.where(
    cb.equal(root.get("status"), OrderStatus.CANCELLED),
    cb.lessThan(
        root.<LocalDateTime>get("createdAt"),
        cutoff
    )
);

int affected = em.createQuery(update).executeUpdate();
```

**Questions:**

- Why is a write transaction required?
- What does `affected` mean?
- Do previously loaded managed entities automatically update their status in memory?
- Does this automatically increment `@Version` and run lifecycle callbacks like normal entity updates?
- If there are pending changes in the context, when should you flush/clear?

**Solution hint:** Bulk update is direct DML; check the affected row count and proactively synchronize the persistence context. Do not assume it has the same version/callback semantics as modifying managed entities.

## 35. Common Mistakes and How to Avoid Them

| Mistake | Why It Is a Problem | How to Fix It |
|---|---|---|
| Using SQL column names in `root.get` | Criteria uses Java persistent attributes | Use `totalAmount` instead of `total_amount` |
| Confusing `CriteriaQuery<T>` and SELECT type | Can cause type mapping errors | Match query type to entity/DTO/scalar |
| Reusing `Predicate` between data/count queries | Predicates are tied to the original root/query | Rebuild via a helper |
| Using `cb.equal(path, null)` for null | Does not clearly express `IS NULL` | `cb.isNull`/`cb.isNotNull` |
| Calling `where` multiple times expecting accumulation | Later calls can replace prior restrictions | Combine predicates via `AND/OR` |
| Mixing `AND/OR` without grouping | Wrong filter logic | Use `cb.and(cb.or(...), ...)` |
| Adding collection fetch join to count query | Wrong count or error when owner is not selected | Separate fetch plan from count |
| Sorting by arbitrary request fields | Runtime error or out-of-scope fields | Whitelist sort keys |
| Treating `distinct` as a fix for all join multiplication | SQL row count can still be huge | Use `EXISTS`/projection/appropriate fetch |
| Empty `IN` without defined semantics | SQL/vendor behavior can differ | Empty = skip filter, false, or validation error |
| Bulk DML then using stale managed objects | Persistence context holds stale state | Intentionally flush/clear/refresh |
| Believing Criteria prevents all SQL injection automatically | Dynamic identifiers/functions can still be unsafe | Bind values, whitelist structure |
| Allowing unfiltered queries on sensitive data | Can expose excessive data | Enforce permission/tenant predicates + pagination |
| Using Criteria for every fixed query | Verbose and hard to read | Use JPQL/HQL where appropriate |
| Testing only on H2 | Does not guarantee production SQL Dialect | Integration test on target DBMS |

## 36. Summary

**The Criteria API is a tool for building query trees with Java code**: start with `CriteriaBuilder`, create `CriteriaQuery` and `Root`, add `Predicate`, `Join`, `Selection`, `Order`, and then execute via `EntityManager.createQuery(...)`. Its primary value lies in **structured dynamic queries**, especially when filters, sorting, and projections vary by request.

Key principles:

1. Distinguish Java attribute names from SQL column names.
2. Build `Predicate` instances from validated data; combine `AND/OR` explicitly.
3. Use bound parameters and whitelist filterable/sortable fields.
4. Separate the data query, count query, and fetch plan; never reuse `Root`/`Predicate` across independent queries.
5. Watch out for to-many joins, duplicate roots, and collection fetch pagination.
6. Use DTO projections when only read data is needed, `EXISTS` for existence checks, and aggregates for summaries.
7. Understand that bulk `CriteriaUpdate`/`CriteriaDelete` bypasses many normal entity-management semantics and can leave the context stale.
8. Use the static metamodel when you want stronger compile-time safety, while still relying on integration tests.
9. Measure SQL, row counts, latency, and execution plans; Criteria does not automatically optimize queries.
10. Enforce transactions, tenancy, and authorization on the server—never treat client filters as a security mechanism.

When a search feature genuinely involves many combinations of conditions, the Criteria API helps turn queries into composable, reusable, and testable Java components. When queries are simple, JPQL/HQL can still be clearer. Choose the right level of abstraction and always verify generated SQL to balance correctness, maintainability, and Hibernate performance.
