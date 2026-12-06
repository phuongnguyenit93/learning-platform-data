# Comparing HQL, Criteria, DTO Projection, and Native SQL for the Same Read Requirement

When reading data with Hibernate, there are several ways to write queries: HQL/JPQL, Criteria API, DTO projection, and native SQL. They are often placed side by side as four equal alternatives, when in fact they address different parts of the problem.

- **HQL** is Hibernate's entity-oriented query language; JPQL is the standardized subset in Jakarta Persistence.
- **Criteria API** is a Java API for building queries out of objects and expressions instead of concatenating query strings.
- **DTO projection** describes the shape of the result the application wants to receive, typically containing only the required fields.
- **Native SQL** allows writing SQL directly for the database.

A DTO projection can be produced using HQL, Criteria, or native SQL. Therefore, a fair comparison needs to use the same read requirement—keeping filters, sorting, pagination, and returned fields identical—and examine how each approach expresses the query and results.

This lesson belongs to the **Integrated Practice** chapter of the *Data Persistence Relational Access ORM Hibernate* module. We will use a unified use case: searching a list of orders by status, customer name, and time range; sorting by creation date; paginating; and returning a compact row of data for a list screen.

## 1. The shared read problem

Suppose a sales application has two main tables:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(160) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total NUMERIC(18, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE INDEX idx_orders_status_created
    ON orders(status, created_at, id);

CREATE INDEX idx_orders_customer
    ON orders(customer_id);
~~~

A list page needs to display:

| Field | Source |
| --- | --- |
| Order ID | `orders.id` |
| Customer name | `customers.name` |
| Created at | `orders.created_at` |
| Total | `orders.total` |
| Status | `orders.status` |

Users can filter by:

- Order status, e.g., `PAID`.
- A partial customer name, e.g., `an`.
- Creation time from `from` to before `to`.
- Page and page size.
- Newest-first order; when timestamps match, larger ID comes first.

The result does not need full `Order`, `Customer`, `OrderLine`, or `Payment` entities. Only five values per row are required.

A suitable DTO:

~~~java
public record OrderReadRow(
    Long id,
    String customerName,
    Instant createdAt,
    BigDecimal total,
    OrderStatus status
) {
    // Additional constructor for native result mapping using JDBC types.
    public OrderReadRow(
            Long id,
            String customerName,
            Timestamp createdAt,
            BigDecimal total,
            String status) {
        this(
            id,
            customerName,
            createdAt.toInstant(),
            total,
            OrderStatus.valueOf(status)
        );
    }
}
~~~

The examples assume `Order.createdAt` is mapped to a Java type compatible with the database timestamp and Hibernate version in use. `LocalDateTime` can be used instead of `Instant` if that is the application's time model; timezone semantics at JDBC/database must be consistent.

## 2. Four concepts not on the same layer

| Term | Nature | Question answered |
| --- | --- | --- |
| HQL | Query language | Which syntax expresses the query? |
| Criteria API | Query-building API | How to build dynamic, structured queries? |
| DTO projection | Result shape | Which data to select and which object to return? |
| Native SQL | Direct SQL | When is direct SQL/database control needed? |

Examples:

- HQL can return `List<Order>` or `List<OrderReadRow>`.
- Criteria API can also return entities, scalars, or `OrderReadRow`.
- Native SQL can return `Object[]`, scalars, entity mappings, or DTOs via result-set mapping.
- DTO projection does not have to pair with a single query language.

To compare fairly, the article separates two questions:

1. Is the query expressed in HQL, Criteria, or SQL?
2. Are the results materialized as entities or DTOs?

For a list screen, a DTO is usually the sensible choice because it avoids hydrating unnecessary entity graphs.

## 3. Minimal entity mappings

Example entities:

~~~java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal total;

    protected Order() {}

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
~~~

Enum:

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}
~~~

The entities above are illustrative models. Field names in HQL/Criteria are Java property names (`createdAt`, `customer`), whereas native SQL uses table/column names (`created_at`, `customer_id`).

## 4. Shared conditions that must stay identical

For the four read approaches to be comparable, the same semantics must be preserved:

~~~text
Input:
  status = PAID
  customerPrefix = "an"
  from = 2026-01-01T00:00:00Z
  to   = 2026-02-01T00:00:00Z
  page = 0
  size = 20

Filter:
  order.status = status
  lower(customer.name) starts with customerPrefix
  createdAt >= from
  createdAt < to

Sort:
  createdAt DESC, id DESC

Output:
  OrderReadRow(id, customerName, createdAt, total, status)
~~~

Using a half-open interval `[from, to)` avoids end-of-day boundary bugs and makes adjacent time ranges easy to chain. If inputs are local dates, convert them to the business timezone before passing them to the query.

Customer names are compared case-insensitively in this example. Whether the database has an index supporting `lower(name)` depends on the database and functional indexes/collations; inspect the execution plan.

## 5. Approach 1: HQL with constructor projection

HQL (Hibernate Query Language) queries entities and entity attributes instead of table/column names. HQL is close to JPQL, though it may offer additional Hibernate-specific features depending on version.

Example using a constructor expression to return a DTO:

~~~java
String hql = """
    select new com.example.orders.OrderReadRow(
        o.id,
        c.name,
        o.createdAt,
        o.total,
        o.status
    )
    from Order o
    join o.customer c
    where o.status = :status
      and lower(c.name) like :customerPattern
      and o.createdAt >= :from
      and o.createdAt < :to
    order by o.createdAt desc, o.id desc
    """;

TypedQuery<OrderReadRow> query =
    entityManager.createQuery(hql, OrderReadRow.class);

query.setParameter("status", status);
query.setParameter("customerPattern", customerPrefix.toLowerCase() + "%");
query.setParameter("from", from);
query.setParameter("to", to);

query.setFirstResult(page * size);
query.setMaxResults(size);

List<OrderReadRow> rows = query.getResultList();
~~~

Jakarta Persistence constructor expressions use the fully qualified class name of the DTO. The DTO constructor must match the number, order, and data types of the selected expressions.

### Strengths of HQL

- Syntax aligns closely with thinking about entities and associations.
- Easy to read when the query has a stable structure.
- Can use constructor projections to avoid creating managed entities.
- Clear parameter binding.
- Can join via association mappings instead of manually writing FKs.
- Supports typed query results via `TypedQuery`.

### Limitations

- Concatenating dynamic HQL strings can become hard to manage with many optional filters.
- Property/class names inside strings are not fully checked by the compiler.
- Long query strings can be hard to refactor when renaming fields.
- HQL features beyond JPQL can reduce portability.
- HQL does not guarantee optimal generated SQL; you must still measure.

## 6. HQL with optional filters

In real applications, the customer prefix or time range may be optional. You can build a list of predicates:

~~~java
StringBuilder hql = new StringBuilder("""
    select new com.example.orders.OrderReadRow(
        o.id, c.name, o.createdAt, o.total, o.status
    )
    from Order o
    join o.customer c
    where o.status = :status
    """);

Map<String, Object> parameters = new HashMap<>();
parameters.put("status", status);

if (customerPrefix != null && !customerPrefix.isBlank()) {
    hql.append(" and lower(c.name) like :customerPattern");
    parameters.put(
        "customerPattern",
        customerPrefix.trim().toLowerCase() + "%"
    );
}

if (from != null) {
    hql.append(" and o.createdAt >= :from");
    parameters.put("from", from);
}

if (to != null) {
    hql.append(" and o.createdAt < :to");
    parameters.put("to", to);
}

hql.append(" order by o.createdAt desc, o.id desc");

TypedQuery<OrderReadRow> query =
    entityManager.createQuery(hql.toString(), OrderReadRow.class);

parameters.forEach(query::setParameter);
query.setFirstResult(page * size);
query.setMaxResults(size);

List<OrderReadRow> rows = query.getResultList();
~~~

Here only program-controlled query fragments are appended. User values are always passed via named parameters.

Do not do:

~~~java
hql.append(" and c.name like '%" + customerPrefix + "%'");
~~~

Concatenating raw input directly into queries can lead to injection, escaping bugs, and failures when values contain quotes. Parameter binding applies to **values**, not column names or sort keywords.

### Dynamic sorting

Never concatenate client-supplied sort fields directly into HQL. Use an allowlist:

~~~java
String sortExpression = switch (sortKey) {
    case "total" -> "o.total";
    case "createdAt" -> "o.createdAt";
    case "id" -> "o.id";
    default -> throw new IllegalArgumentException("Unsupported sort");
};

String direction = descending ? "desc" : "asc";

hql.append(" order by ")
   .append(sortExpression)
   .append(' ')
   .append(direction)
   .append(", o.id desc");
~~~

`sortExpression` and `direction` are selected from fixed values in code, never taken verbatim from the request.

## 7. HQL returning entities instead of DTOs

HQL can also return entities:

~~~java
List<Order> orders = entityManager.createQuery(
    """
    select o
    from Order o
    join fetch o.customer
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    Order.class
)
.setParameter("status", status)
.getResultList();
~~~

This choice suits cases where business logic needs to manipulate managed entities, modify state, or use lifecycle/cascades within a transaction.

For a screen that only reads five fields, entity results can be more expensive than necessary:

- Hibernate creates managed entity instances.
- The persistence context tracks identity/state.
- Associations may be lazy-loaded unexpectedly.
- Mapping to DTOs must happen inside the transaction.
- Collection fetch joins can multiply rows.

HQL does not automatically imply DTOs, nor does HQL imply entities. Result shape depends on the `select` clause.

## 8. Count query for pagination in HQL

If the API needs total page count, the page query and count query must share the exact same filter conditions.

~~~java
String countHql = """
    select count(o.id)
    from Order o
    join o.customer c
    where o.status = :status
      and lower(c.name) like :customerPattern
      and o.createdAt >= :from
      and o.createdAt < :to
    """;

Long total = entityManager.createQuery(countHql, Long.class)
    .setParameter("status", status)
    .setParameter("customerPattern", customerPrefix.toLowerCase() + "%")
    .setParameter("from", from)
    .setParameter("to", to)
    .getSingleResult();
~~~

Count queries usually do not need `order by` or fetch joins. If joins multiply root rows, `count(distinct o.id)` may be needed instead of `count(o.id)`.

Do not count on a query with a collection fetch join while keeping all joins intact; the count query should be tailored to reflect the count of root records.

## 9. Approach 2: Criteria API

The Criteria API builds queries using Java objects: `CriteriaBuilder`, `CriteriaQuery`, `Root`, `Join`, `Predicate`, `Order`, and selections.

The same read problem:

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<OrderReadRow> cq =
    cb.createQuery(OrderReadRow.class);

Root<Order> order = cq.from(Order.class);
Join<Order, Customer> customer =
    order.join("customer", JoinType.INNER);

List<Predicate> predicates = new ArrayList<>();

predicates.add(
    cb.equal(order.get("status"), status)
);

if (customerPrefix != null && !customerPrefix.isBlank()) {
    predicates.add(
        cb.like(
            cb.lower(customer.get("name")),
            customerPrefix.trim().toLowerCase() + "%"
        )
    );
}

if (from != null) {
    predicates.add(
        cb.greaterThanOrEqualTo(order.get("createdAt"), from)
    );
}

if (to != null) {
    predicates.add(
        cb.lessThan(order.get("createdAt"), to)
    );
}

cq.select(cb.construct(
    OrderReadRow.class,
    order.get("id"),
    customer.get("name"),
    order.get("createdAt"),
    order.get("total"),
    order.get("status")
));

cq.where(predicates.toArray(Predicate[]::new));

cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);

TypedQuery<OrderReadRow> query = entityManager.createQuery(cq);
query.setFirstResult(page * size);
query.setMaxResults(size);

List<OrderReadRow> rows = query.getResultList();
~~~

This is also a DTO projection: Criteria expresses the query, and `cb.construct` builds `OrderReadRow`.

### Strengths of Criteria

- Easy to add/remove predicates based on input.
- No HQL string concatenation.
- Predicate builders can be reused.
- The Java compiler checks more types and expressions than string queries.
- Fits search screens with many optional filters.
- Can construct both data and count queries from the same filter criteria.

### Limitations

- More verbose than HQL.
- Long queries can be hard to read due to many object variables.
- Using string attribute names still carries the risk of renames not being caught by the compiler.
- Criteria does not automatically produce better SQL than HQL.
- Readers must understand the Criteria API and query object graph.

## 10. Criteria with static metamodel

If the project generates a JPA static metamodel, string attribute names can be replaced with metamodel attributes:

~~~java
Root<Order> order = cq.from(Order.class);

Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.INNER);

Path<Instant> createdAt = order.get(Order_.createdAt);
Path<OrderStatus> orderStatus = order.get(Order_.status);
Path<String> customerName = customer.get(Customer_.name);
~~~

Static metamodel improves compile-time detection when renaming entity attributes and preserves type information. In return, the build must configure an annotation processor compatible with the Jakarta Persistence/Hibernate version.

If the project does not use a metamodel generator, string-based Criteria remains valid; rely on tests and careful refactoring.

## 11. Reusing predicates in Criteria

A useful pattern is extracting predicate logic:

~~~java
private List<Predicate> buildOrderPredicates(
        CriteriaBuilder cb,
        Root<Order> order,
        Join<Order, Customer> customer,
        OrderSearchFilter filter) {

    List<Predicate> predicates = new ArrayList<>();

    if (filter.status() != null) {
        predicates.add(
            cb.equal(order.get("status"), filter.status())
        );
    }

    if (filter.customerPrefix() != null
            && !filter.customerPrefix().isBlank()) {
        predicates.add(
            cb.like(
                cb.lower(customer.get("name")),
                filter.customerPrefix().trim().toLowerCase() + "%"
            )
        );
    }

    if (filter.from() != null) {
        predicates.add(
            cb.greaterThanOrEqualTo(
                order.get("createdAt"),
                filter.from()
            )
        );
    }

    if (filter.to() != null) {
        predicates.add(
            cb.lessThan(order.get("createdAt"), filter.to())
        );
    }

    return predicates;
}
~~~

The predicate set can be applied to both the data query and the count query. However, each query still needs to create its own `Root`/`Join` belonging to that `CriteriaQuery`; do not reuse a `Path`/`Predicate` bound to a different query object.

## 12. Criteria count query

The count query needs the same filters, with count as the selection:

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<Long> countCq = cb.createQuery(Long.class);
Root<Order> countOrder = countCq.from(Order.class);
Join<Order, Customer> countCustomer =
    countOrder.join("customer", JoinType.INNER);

List<Predicate> countPredicates =
    buildOrderPredicates(
        cb, countOrder, countCustomer, filter
    );

countCq.select(cb.count(countOrder.get("id")));
countCq.where(countPredicates.toArray(Predicate[]::new));

Long total = entityManager.createQuery(countCq)
    .getSingleResult();
~~~

If joining a collection for filtering and one Order matches multiple rows, use `countDistinct` when semantics require counting each Order once:

~~~java
countCq.select(cb.countDistinct(countOrder.get("id")));
~~~

Do not apply `countDistinct` automatically; it can incur extra sort/hash work. Design joins and count semantics accurately for the actual relationships.

## 13. Criteria dynamic sorting

You can map sort keys to an allowlisted expression:

~~~java
Path<?> sortPath = switch (filter.sortBy()) {
    case "total" -> order.get("total");
    case "createdAt" -> order.get("createdAt");
    case "id" -> order.get("id");
    default -> throw new IllegalArgumentException("Unsupported sort");
};

jakarta.persistence.criteria.Order sortOrder = filter.descending()
    ? cb.desc(sortPath)
    : cb.asc(sortPath);

cq.orderBy(sortOrder, cb.desc(order.get("id")));
~~~

The example above uses the fully qualified Criteria `Order` type name to distinguish it from the domain model entity `Order`. If the project has migrated to Jakarta Persistence, the corresponding import is `jakarta.persistence.criteria.Order`.

Sort keys must always be validated before entering the query. If stronger compile-time typing is desired, create separate switch branches with the corresponding expression types.

## 14. Is Criteria always type-safe?

The Criteria object model provides type information, though the degree of type safety depends on how it is written:

- `root.get("createdAt")` uses a string; the compiler does not know whether that attribute exists.
- `root.get(Order_.createdAt)` uses the metamodel; the compiler verifies it better.
- `cb.equal` and comparison expressions have generic typing, though some APIs still permit broad types.
- DTO constructors via `cb.construct` require a matching constructor at runtime; the Java compiler cannot always fully verify the selection list.

Criteria gives queries structure and less string coupling, but does not replace compile/test/runtime validation.

## 15. Approach 3: DTO projection is a result shape

DTO projection means the query returns objects containing only the data the application needs. It avoids creating a full managed entity graph for a read model.

Example DTO:

~~~java
public record OrderReadRow(
    Long id,
    String customerName,
    Instant createdAt,
    BigDecimal total,
    OrderStatus status
) {}
~~~

A DTO can be produced using:

| Query technique | How the DTO is created |
| --- | --- |
| HQL/JPQL | `select new ...(...)` |
| Criteria | `cb.construct(...)` |
| Spring Data interface projection | Getter interface mapped from selected values |
| Native SQL | `@SqlResultSetMapping`, Hibernate result mapping, or manual mapping |

Therefore, DTO projection is not a separate query language. When someone says "use DTO projection instead of HQL", clarify: they likely mean returning a DTO instead of an entity result, while the query itself can still be HQL.

## 16. DTO constructor projection with HQL

This is the example already shown in the HQL section:

~~~java
TypedQuery<OrderReadRow> query = entityManager.createQuery(
    """
    select new com.example.orders.OrderReadRow(
        o.id,
        c.name,
        o.createdAt,
        o.total,
        o.status
    )
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    OrderReadRow.class
);
~~~

The advantage is that the query and result shape sit side by side. Developers reading `select` see exactly which values the DTO receives.

A constructor projection normally does not place the DTO into the persistence context as a managed entity. If a DTO has a field that is an entity reference instead of a scalar/value, understand the result type clearly and avoid turning the DTO into an unintended entity graph.

## 17. DTO projection with Spring Data interfaces

Spring Data JPA supports interface projections across many repository query patterns:

~~~java
public interface OrderSummaryView {
    Long getId();
    String getCustomerName();
    Instant getCreatedAt();
    BigDecimal getTotal();
}
~~~

The repository can declare matching query aliases:

~~~java
@Query("""
    select
        o.id as id,
        c.name as customerName,
        o.createdAt as createdAt,
        o.total as total
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
List<OrderSummaryView> findSummaries(OrderStatus status);
~~~

Interface projections may be implemented by Spring Data via projection proxies/tuple mapping depending on the query and provider. Aliases must match the desired property names.

### Interface projection or record DTO?

| Interface projection | Constructor/record DTO |
| --- | --- |
| Easy to declare a getter view | Concrete result type |
| Useful for repository projections | Useful for service/API contracts |
| Can use projection proxies | Creates an explicit DTO object |
| Nested projections need care | Constructor types/order must match |
| Mapping depends on Spring Data | JPQL constructor expression is standard JPA |

Not every projection interface is as optimal as a scalar DTO; nested projections or association getters can trigger extra loads. Inspect the actual SQL.

## 18. DTO projection does not guarantee every query is fast

DTOs can reduce entity hydration and L1 cache overhead, yet a query can still be slow if:

- Filters cannot use an index.
- Join cardinality is large.
- Sorting spills to disk/temp files.
- The query returns too many rows.
- The count query is expensive.
- The database is lock-waiting or saturated.
- The driver must transfer large volumes of data.
- The DTO includes many unnecessary columns.

Evaluate execution plans, rows scanned/returned, transfer size, and application mapping time. DTOs control result shape; they do not automatically optimize the database query plan.

## 19. Approach 4: native SQL

Native SQL directly uses table/column names and database syntax:

~~~sql
select
    o.id as order_id,
    c.name as customer_name,
    o.created_at,
    o.total,
    o.status
from orders o
join customers c on c.id = o.customer_id
where o.status = :status
  and lower(c.name) like :customer_pattern
  and o.created_at >= :from_time
  and o.created_at < :to_time
order by o.created_at desc, o.id desc
~~~

It can be executed through JPA:

~~~java
Query query = entityManager.createNativeQuery(sql);

query.setParameter("status", status.name());
query.setParameter("customer_pattern", prefix.toLowerCase() + "%");
query.setParameter("from_time", from);
query.setParameter("to_time", to);
query.setFirstResult(page * size);
query.setMaxResults(size);

List<?> rawRows = query.getResultList();
~~~

For native queries without declared result mappings, JPA typically returns scalars or `Object[]` for multiple selected columns. Do not let application code scatter index lookups and casts across many places.

## 20. Mapping native SQL to a DTO

A standard Jakarta Persistence approach is declaring `@SqlResultSetMapping` with `@ConstructorResult`:

~~~java
@SqlResultSetMapping(
    name = "OrderReadRowMapping",
    classes = @ConstructorResult(
        targetClass = OrderReadRow.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "customer_name", type = String.class),
            @ColumnResult(name = "created_at", type = Timestamp.class),
            @ColumnResult(name = "total", type = BigDecimal.class),
            @ColumnResult(name = "status", type = String.class)
        }
    )
)
@Entity
@Table(name = "orders")
public class Order {
    // Entity mapping
}
~~~

Then:

~~~java
@SuppressWarnings("unchecked")
List<OrderReadRow> rows = entityManager
    .createNativeQuery(sql, "OrderReadRowMapping")
    .setParameter("status", status.name())
    .setParameter("customer_pattern", prefix.toLowerCase() + "%")
    .setParameter("from_time", from)
    .setParameter("to_time", to)
    .setFirstResult(page * size)
    .setMaxResults(size)
    .getResultList();
~~~

The DTO constructor must accept the exact mapped Java types. The example above illustrates mapping `created_at` to `Timestamp` and `status` to `String`. The additional constructor in `OrderReadRow` converts them to `Instant` and `OrderStatus`. In a complete example, `java.sql.Timestamp` must be imported. If the database/driver returns a different type, adjust the constructor/result mapping to match the actual Java type.

Column labels must match `@ColumnResult` exactly. Note that databases may normalize aliases according to uppercase/lowercase folding rules; verify the dialect/driver behavior.

### Native result mapping is part of the work

When using native SQL, developers must manage:

- Column aliases.
- JDBC types and Java types.
- Enum conversions.
- Temporal conversions/timezones.
- Nullability.
- Numeric precision/scale.
- Constructor signatures.
- Mapping behavior across databases/drivers.

This provides greater control, at the cost of extra code to maintain.

## 21. Native SQL with entity results

Native SQL can also return entities if result columns suffice for Hibernate to hydrate the entity:

~~~java
List<Order> orders = entityManager
    .createNativeQuery(
        "select * from orders where status = :status",
        Order.class
    )
    .setParameter("status", status.name())
    .getResultList();
~~~

The query must return columns matching the entity mapping, including required fields/identifiers. Associations and inheritance mappings can complicate native entity results.

If you are only reading a view/list, a DTO result is usually clearer than an entity mapping. If returning entities, understand the persistence context, managed state, and synchronization semantics of native queries.

## 22. Native SQL can leverage database-specific features

Native SQL is worth considering when you need:

- Window functions.
- Common Table Expressions (CTEs), recursive queries.
- Vendor-specific JSON/array operators.
- Full-text search operators.
- Lateral joins.
- Hints or optimizer-specific features.
- Stored procedures.
- Database-specific date/time or analytic functions.
- Query plans requiring structures hard to express in portable JPQL/HQL.

Example window function ranking orders per customer:

~~~sql
select
    o.id,
    o.customer_id,
    o.total,
    row_number() over (
        partition by o.customer_id
        order by o.created_at desc, o.id desc
    ) as row_num
from orders o
~~~

When the database supports it well and the query needs that capability, native SQL can be a sensible choice. In return, the query is more tightly coupled to the dialect/database and schema names.

## 23. Count query for native SQL

With native pagination, a separate count query is needed if the API requires the total:

~~~sql
select count(*)
from orders o
join customers c on c.id = o.customer_id
where o.status = :status
  and lower(c.name) like :customer_pattern
  and o.created_at >= :from_time
  and o.created_at < :to_time
~~~

In Spring Data, native paged queries usually need an explicit `countQuery` for complex SQL:

~~~java
@Query(
    value = """
        select
            o.id as order_id,
            c.name as customer_name,
            o.created_at,
            o.total,
            o.status
        from orders o
        join customers c on c.id = o.customer_id
        where o.status = :status
        order by o.created_at desc, o.id desc
        """,
    countQuery = """
        select count(*)
        from orders o
        join customers c on c.id = o.customer_id
        where o.status = :status
        """,
    nativeQuery = true
)
Page<Object[]> findNativePage(OrderStatus status, Pageable pageable);
~~~

This is an illustrative skeleton. For queries with multiple optional filters, both `value` and `countQuery` must use the exact same predicates. Some databases/dialects have pagination syntax limits; Spring Data/the provider will generate or apply pagination according to their capabilities.

If the API only needs `hasNext` or cursor pagination, you can design a query fetching `size + 1` rows and avoid a full count if business rules allow.

## 24. Comparing the same requirement: four versions

| Criterion | HQL | Criteria | DTO projection | Native SQL |
| --- | --- | --- | --- | --- |
| Nature | Query language | Query-building API | Result shape | Direct SQL |
| Expressing filters | String/parameters | Predicate objects | Depends on source query | SQL/parameters |
| Dynamic queries | Controlled string building possible | Very suitable | Does not decide query construction | Safe dynamic SQL building possible |
| Type safety | Partial, mainly runtime for query strings | Better with static metamodel | Constructor/interface contract | Lower, depends on mapping |
| Entity awareness | Yes | Yes | May not need entities | Does not understand mappings unless result-mapped |
| Portability | JPQL subset portable; HQL extensions specific | JPA Criteria portable | Depends on implementation | Lower, DB-dependent |
| SQL control | Provider generates SQL | Provider generates SQL | Does not determine SQL | High |
| DTO support | Constructor projection | `cb.construct` | Is the goal itself | Result mapping/manual mapping |
| Maintainability | Good for stable queries | Good for complex filters, though verbose | Good for read contracts | Requires alias/type/schema discipline |
| Best fit | Clear queries, few variants | Dynamic search/filter | Read models/APIs/lists/reports | DB-specific/complex SQL |

No option is always the fastest. HQL and Criteria usually pass through the same Hibernate query engine and can generate equivalent SQL when expressing the same query. Native SQL offers greater SQL control, but is not automatically faster.

## 25. Comparing readability and maintainability

### HQL

Queries are usually concise and close to the domain:

~~~java
select new OrderReadRow(...)
from Order o
join o.customer c
where o.status = :status
~~~

Readers see entities and associations directly. This is often the most approachable choice for queries with a fixed shape.

### Criteria

Queries are represented as multiple Java objects:

~~~java
cb.equal(order.get("status"), status);
cb.lessThan(order.get("createdAt"), to);
~~~

More code, yet advantageous when the number of filters varies per request and predicate builders need to be reused.

### DTO projection

Makes the read model contract explicit:

~~~java
public record OrderReadRow(...) {}
~~~

It decouples the API from the entity graph and avoids returning unneeded fields.

### Native SQL

Very clear when developers know the schema and SQL, though it requires maintaining aliases, types, dialect differences, and migrations when changing databases.

## 26. Comparing performance properly

You cannot conclude from a naive single-query benchmark that HQL is faster than Criteria or native SQL is faster than HQL. Given the same logic, Hibernate generally translates HQL/Criteria into SQL and sends it through the same JDBC driver/database.

Factors that typically dictate performance more than syntax:

- Execution plan and indexes.
- Number of rows the database must read.
- Join cardinality and row multiplication.
- Number of columns returned.
- Number of SQL round trips.
- Count query cost.
- Driver fetch behavior.
- Entity hydration vs DTO materialization.
- Persistence context size.
- Cache state.
- Transaction isolation/lock waits.
- Network latency.

An HQL DTO query can outperform an HQL entity query because it skips entity graph hydration; however, that is a difference in result shape/fetch behavior, not HQL string speed itself.

## 27. Reading query plans and actual SQL

With HQL/Criteria, inspect the SQL Hibernate generates. With native SQL, inspect the SQL written. In both cases, the database execution plan reveals how the DB executes it.

Process:

1. Enable SQL logging or datasource query capture in a test environment.
2. Verify SQL and bind parameter types.
3. Run `EXPLAIN` or the database's execution plan tool.
4. Check index scans/seeks, sequential scans, joins, sorts, and estimates.
5. Compare estimated rows vs actual rows if the DB supports it.
6. Measure execution time, rows returned, and network payload.
7. Measure both endpoint latency and application-side mapping time.

Do not enable bind-value TRACE broadly in production if values contain sensitive data. Use sampling/redaction and safe environments.

## 28. Pagination: offset, keyset, and stable ordering

HQL, Criteria, and native SQL can all paginate, yet pagination semantics must remain consistent.

Offset pagination:

~~~text
page = 0, size = 20 -> rows 1..20
page = 1, size = 20 -> rows 21..40
~~~

Its advantage is ease of use for UIs with page numbers. Its downside is that large offsets can be costly, and data changes between requests can duplicate or skip rows.

Sorting must have a stable tie-breaker:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Sorting solely by `created_at` lets rows with identical timestamps shift order across queries.

Keyset pagination uses the last cursor:

~~~sql
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND id < :lastId)
ORDER BY created_at DESC, id DESC
FETCH FIRST :size ROWS ONLY
~~~

Row-limit syntax varies across databases; Hibernate/JPA can use `setMaxResults` with an appropriate query. Keyset is usually more efficient for large datasets, but requires a cursor containing all sort keys and stable filters.

## 29. Count queries can be a separate bottleneck

An API returning `Page<T>` typically executes:

1. A query fetching content.
2. A `count(*)` query computing the total.

With filtered joins, the count query can be as expensive as or more expensive than the content query. If users do not need an exact total page count, consider `Slice`, `hasNext`, or cursor pagination.

Do not simply copy the data query and swap `select` for `count` while leaving fetch joins, ordering, or complex projections intact. Design the count query around the root rows to be counted.

## 30. Optional filters and SQL plans

A common query pattern:

~~~sql
WHERE (:status IS NULL OR o.status = :status)
  AND (:from IS NULL OR o.created_at >= :from)
~~~

It is convenient because only one query string is needed, yet `parameter is null OR column = parameter` predicates can make it harder for the optimizer to use indexes or choose good plans depending on the database/statistics.

Two options:

- Build predicates dynamically only for provided filters.
- Use a fixed query if the database optimizer handles it well and the workload has been measured.

HQL string builders and Criteria both support dynamic predicates. Native SQL can also assemble fragments, provided only code-controlled fragments/identifiers are appended and all values are bound.

## 31. Nulls, case sensitivity, and time must match

When comparing query implementations, identical inputs are not enough; semantics must also match.

### Null semantics

`column = NULL` is not equivalent to `column IS NULL`. Use parameter predicates deliberately and decide whether null input means "omit filter" or "find rows with null".

### Case sensitivity

`lower(name) like ...` may produce different results from collation-specific `ILIKE`, case-insensitive collations, or accent folding. HQL/Criteria/native must enforce the same business rules.

### Timezone

`Instant`, `OffsetDateTime`, `LocalDateTime`, and SQL timestamps do not share identical semantics. Define a canonical timezone and convert inputs before querying. Use half-open intervals `[from, to)` where appropriate.

### Decimal

`BigDecimal` precision/scale and rounding must stay consistent. Do not cast totals to floating point in native queries if the business requires exact monetary values.

## 32. Joins and association mappings

HQL/Criteria can join along associations:

~~~java
join o.customer c
~~~

This uses the `Order.customer` mapping to determine the join condition.

Native SQL must write the join condition explicitly:

~~~sql
join customers c on c.id = o.customer_id
~~~

Benefits of association joins:

- Property names reflect the domain model.
- FK mapping is managed on the entity.
- Less repetition of schema details.
- Easier to change column names if mappings change.

Benefits of native joins:

- Can join tables/views not mapped as entities.
- Can use database-specific join syntax.
- Exact control over conditions and optimizer hints if supported by the DB.

Association joins do not guarantee an optimal query; poor mappings or mismatched cardinalities still produce expensive SQL.

## 33. HQL/Criteria query cache and Hibernate cache

HQL and Criteria can participate in Hibernate query caching if configured and hinted properly. Native queries also have cache-specific support depending on Hibernate/provider configuration, though query spaces and invalidation must be understood.

Do not enable query caching solely because a query is read-only. Caching fits when:

- The query repeats frequently.
- Results change infrequently.
- The cache provider is configured with bounds.
- Invalidation behavior is clear.
- Hit/miss metrics demonstrate a benefit.

DTO projections do not automatically enable query caching nor guarantee cacheable results. Caching is a separate decision from query/result semantics.

## 34. Read-only transactions and entity state

For read use cases, you can use:

~~~java
@Transactional(readOnly = true)
public List<OrderReadRow> search(...) {
    // execute read query
}
~~~

Read-only transactions express intent and some frameworks/providers can optimize flush behavior. However, they do not turn queries into DTOs, reduce selected columns, or guarantee the database forbids writes.

DTO projections usually reduce managed entity state because results are not entities. If a query returns entities, they can still become managed in the persistence context even when the method is read-only; exact optimizations depend on Spring/Hibernate configuration.

## 35. Security: parameter binding and tenant/authorization filters

HQL, Criteria, and native SQL must all validate and control inputs.

- Bind values via parameters.
- Allowlist sort columns/directions.
- Never concatenate raw user input into query strings.
- Check access permissions before executing queries.
- If data is multi-tenant, apply tenant restrictions per the chosen architecture.
- Do not assume native SQL automatically inherits all Hibernate filters or entity-level restrictions.
- Test both native and ORM query paths.

Parameter binding example:

~~~java
query.setParameter("status", status);
~~~

Unsafe:

~~~java
String sql = "select * from orders where status = '" + input + "'";
~~~

Criteria reduces string concatenation risks, but does not replace authorization and input validation.

## 36. Spring Data repositories: choosing style by complexity

A repository can combine multiple styles:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long> {

    @Query("""
        select new com.example.orders.OrderReadRow(
            o.id, c.name, o.createdAt, o.total, o.status
        )
        from Order o
        join o.customer c
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """)
    List<OrderReadRow> findReadRows(OrderStatus status);
}
~~~

For complex filters and many combinations:

- Spring Data `Specification` can build Criteria predicates.
- Custom repository implementations can use the Criteria API.
- HQL `@Query` fits stable, readable queries.
- Native `@Query` fits when SQL-specific behavior is required.
- Projection interfaces/DTOs determine the result shape.

There is no need to force an entire repository into a single style. Pick the clearest and most testable approach for each query.

## 37. Criteria pattern for data and count queries

When the same filter set is needed twice, extract a helper to build predicates while creating separate query roots:

~~~java
private Predicate[] predicatesFor(
        CriteriaBuilder cb,
        Root<Order> order,
        Join<Order, Customer> customer,
        OrderSearchFilter filter) {

    List<Predicate> result = new ArrayList<>();

    if (filter.status() != null) {
        result.add(cb.equal(order.get("status"), filter.status()));
    }

    if (filter.customerPrefix() != null
            && !filter.customerPrefix().isBlank()) {
        result.add(cb.like(
            cb.lower(customer.get("name")),
            filter.customerPrefix().trim().toLowerCase() + "%"
        ));
    }

    if (filter.from() != null) {
        result.add(cb.greaterThanOrEqualTo(
            order.get("createdAt"), filter.from()
        ));
    }

    if (filter.to() != null) {
        result.add(cb.lessThan(order.get("createdAt"), filter.to()));
    }

    return result.toArray(Predicate[]::new);
}
~~~

Both the data query and count query call the helper while passing their own `Root`/`Join`. Criteria nodes are bound to a query tree; never share a single `Predicate` instance across two independent `CriteriaQuery` instances.

## 38. Testing all four read approaches on the same fixture

Create a small fixture containing:

- Customers Alice and An.
- Customer Bob.
- Some Orders in `PAID`/`NEW` status.
- Two Orders with the exact same `createdAt` to test tie-breaking.
- Orders right before/after `from` and `to`.
- A customer name with mixed uppercase/lowercase letters.

With the same `OrderSearchFilter`, run:

1. HQL constructor projection.
2. Criteria constructor projection.
3. DTO projection via Spring Data (or HQL/Criteria).
4. Native SQL result mapping.

Compare:

- Identical IDs and identical ordering.
- Identical customer names.
- Identical decimal totals.
- Identical time boundaries.
- Identical total counts.
- Identical behavior when optional filters are null.
- Identical page boundaries and tie-breakers.

This catches semantic differences before benchmarking.

## 39. Checking the number of SQL statements

Hibernate Statistics can be enabled in integration tests:

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

After resetting statistics and running the query:

~~~java
Statistics statistics = sessionFactory.getStatistics();
statistics.clear();

List<OrderReadRow> rows = orderReader.search(filter);

long statements = statistics.getPrepareStatementCount();
~~~

For native SQL, Hibernate statistics can count statements executed via Hibernate; if using JDBC directly outside `SessionFactory`, datasource-level instrumentation is needed for complete observation.

Do not compare only statement counts. One query can return millions of rows while three smaller queries run faster. Record rows, execution plan, payload, p95/p99, and application mapping time.

## 40. Benchmarking fairly

To compare:

- Use the same database and dataset.
- Use the same indexes/statistics.
- Use the same bind values and result shape.
- Warm up the JVM, connection pool, and database cache.
- Run multiple iterations; never conclude from a single run.
- Compare cold-cache and warm-cache if production encounters both.
- Measure content queries and count queries separately.
- Record throughput, p50/p95/p99, and allocations.
- Do not enable SQL TRACE for one implementation while disabling it for another.
- Inspect execution plans to understand differences.

If HQL and Criteria generate the same SQL, performance is usually very close. If native SQL is significantly faster, look for the real difference in the SQL plan, hints, selected columns, joins, or bind types rather than attributing it purely to query language.

## 41. Troubleshooting by symptom

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| HQL reports unknown entity/property | Used table/column name instead of entity/attribute name | Check mappings and HQL paths |
| Criteria compiles yet fails at runtime on attribute | Wrong string path | Use static metamodel and integration tests |
| DTO constructor mismatch | Wrong order/type/constructor | Match select expressions with DTO constructor |
| Native returns `Object[]` | No result mapping declared | Use `@SqlResultSetMapping` or appropriate mapping |
| Native temporal type differs from expected | JDBC driver/dialect mapping | Inspect `ColumnResult` and conversions |
| HQL/Criteria has N+1 | Accessing lazy associations or eager secondary selects | DTO/fetch plan/batch fetching |
| Native query misses tenant restriction | Native SQL does not inherit all ORM filters automatically | Add appropriate predicates/policies |
| Page content correct, total wrong | Count query missing or has extra joins/filters | Synchronize count semantics |
| Page duplicates/misses rows | Non-unique sort or changing data | Add tie-breaker/keyset |
| Optional filters slow down query | OR-null predicates or poor plan | Dynamic predicates/EXPLAIN |
| Native SQL runs on DB A but fails on DB B | Vendor-specific syntax/types | Separate dialects or keep query portable |
| Criteria is too long | Too many builder fragments | Extract predicate/query factories carefully |

## 42. Anti-patterns to avoid

**1. Using native SQL for every query assuming it is always faster.**

Native SQL offers control, yet increases coupling to schema/database and mapping burden. Prove benefits with execution plans and benchmarks.

**2. Using Criteria for very simple static queries.**

A query of a few lines is far more readable in HQL/JPQL. Criteria shines when queries need composition/dynamic predicates.

**3. Calling DTO projection a query language.**

DTO is a result shape. Specify whether the query is written in HQL, Criteria, Spring Data, or native SQL.

**4. Returning entities for a read endpoint needing only a few fields.**

This can hydrate excessive state and cause serializers to trigger lazy loading. Use DTOs where appropriate.

**5. Concatenating input into HQL/SQL.**

Bind values; allowlist identifiers/sort expressions.

**6. Using the exact same data query as the count query by swapping SELECT.**

Fetch joins, distinct, and joins can make counts wrong or expensive.

**7. Paginating collection fetch joins.**

SQL rows can multiply by collection size; root entity paging breaks down.

**8. Comparing performance by timing a single run.**

JIT, caches, DB load, and network variance skew single measurements.

**9. Assuming native SQL inherits all Hibernate behavior.**

Native SQL does not automatically understand all mapping filters, entity graphs, dirty checking, or tenant restrictions.

## 43. Quick selection table by requirement

| Requirement | Reasonable starting point |
| --- | --- |
| Simple, fixed query reading entities | HQL/JPQL |
| Simple query fetching only certain fields | HQL/JPQL DTO projection |
| Many optional filters | Criteria or controlled HQL builder |
| Search API with dynamic sort/filter | Criteria + DTO projection |
| Report needing clear aggregates/joins | HQL/Criteria projection; native if DB features needed |
| Using window functions/CTEs/vendor operators | Native SQL |
| Need portability across databases | JPQL/Criteria and portable functions |
| Query plan requires fine-grained control | Native SQL after benchmarking |
| Stable API read model | DTO projection via appropriate query |
| Need entity lifecycle/cascades for updates | Entity query inside transaction |

This is a starting point, not a rigid law. Small, readable, well-measured queries matter more than forcing one technology across the whole module.

## 44. Decision workflow

~~~text
Start from the read requirement
        |
        v
Need managed entity lifecycle?
   |                  |
  Yes                 No
   |                  |
HQL/Criteria       Only specific fields needed?
entity query          |
                  DTO projection
                      |
                      v
             Static or dynamic query?
                |           |
              Static      Dynamic
                |           |
             HQL/JPQL    Criteria or
                         HQL builder
                \           /
                 \         /
                  v       v
            Need DB-specific features?
                  |          |
                 Yes         No
                  |          |
             Native SQL   ORM query
                  \          /
                   v        v
              Test semantics + SQL
                       |
                       v
              Benchmark same workload
~~~

A practical workflow:

1. Write down the required fields/filters/sorts/pagination.
2. Choose result shape: entity, scalar, DTO, or aggregate.
3. Choose HQL/Criteria/native based on dynamism and SQL needs.
4. Write data query and count query with matching semantics.
5. Verify parameter binding, nulls, timezones, and ordering.
6. Run integration tests against the same fixture.
7. Inspect SQL and execution plans.
8. Benchmark under the same workload.
9. Pick the most maintainable solution meeting target latency/throughput.

## 45. Practice exercises

**Exercise 1 — HQL entity result**

Write HQL fetching Orders in `PAID` status with Customer, returning `List<Order>`. Check which associations are loaded and query count when iterating the list.

**Exercise 2 — HQL DTO**

Convert the query above to `OrderReadRow`. Select only ID, customer name, created time, and total. Compare entity load counts and SQL payloads.

**Exercise 3 — Criteria filters**

Make status, customer prefix, from, and to all optional. Write a helper creating predicates and the corresponding count query.

**Exercise 4 — DTO projection**

Create an `OrderSummaryView` interface or record DTO. Verify the serializer needs no access to entity associations.

**Exercise 5 — Native SQL**

Write a native query with the same filters. Use result-set mapping to return a DTO; do not return `Object[]` to the service/API.

**Exercise 6 — Pagination**

Create two Orders with the same timestamp. Confirm sorting `(createdAt DESC, id DESC)` produces stable ordering. Try offset and keyset.

**Exercise 7 — Query plan**

Run EXPLAIN on HQL-generated SQL and equivalent native SQL. Record indexes, join strategies, estimated/actual rows, and execution time.

**Exercise 8 — Count query**

Create a customer with many Orders. Confirm count counts Orders, not multiplied by joins/collections.

**Exercise 9 — Security**

Try a customer prefix containing quotes and SQL-like strings. Confirm parameter binding does not alter query structure.

**Exercise 10 — Portability**

Run the queries on two databases if supported. Document differences in timestamps, case-insensitive matching, pagination, and native result types.

## 46. Checklist before taking a read query to production

- Does the query have accurate filters and null semantics?
- Is parameter binding used for all values?
- Are sort keys allowlisted with a stable tie-breaker?
- Do page content and count share identical conditions?
- Are only the required fields selected?
- Is an unnecessary entity graph being created?
- Is there risk of N+1 or row multiplication?
- Do DTO constructors/result mappings match Java/JDBC types?
- Does native SQL match the dialect and include authorization predicates?
- Are tenant/soft-delete/security restrictions applied on every query path?
- Are boundary timestamps and decimal precision tested?
- Are there integration tests on the target database/driver?
- Have SQL and execution plans been inspected?
- Have query counts, rows, p95/p99, and memory been measured?
- Have alternatives been benchmarked under identical conditions?
- Can you explain the reason for choosing the query technique?

## 47. Summary

HQL, Criteria API, DTO projection, and native SQL are not four competitors solving the same layer of the problem. HQL and Criteria are ways to express queries; native SQL is writing SQL directly; DTO projection is shaping the read result. A DTO can be produced by HQL, Criteria, or native SQL alike.

For the same requirement of searching and paginating Orders:

1. **HQL** is readable for stable, entity-oriented queries and can constructor-project directly to a DTO.
2. **Criteria API** fits when many optional filters/sorts must be composed from Java objects; static metamodels improve type safety.
3. **DTO projection** returns only needed fields, reduces entity hydration, and avoids lazy graph dependencies in read endpoints.
4. **Native SQL** fits when database-specific features or exact SQL control are needed, at the cost of managing dialects, aliases, JDBC types, and result mappings.
5. No query language guarantees performance on its own; indexes, execution plans, cardinality, row counts, round trips, and transactions determine most of the cost.
6. Data queries and count queries must preserve identical semantics; pagination needs stable sorting and can use keyset for large datasets.
7. Using the same fixture and workload is the reliable way to compare correctness and performance.

Start from the **read model and use-case needs**, pick the suitable query technique, and verify with integration tests, SQL inspection, and execution plans. That keeps the application both maintainable and measurably performant.

## References

- [Hibernate ORM 6.6 User Guide — HQL and query language](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/)
- [Hibernate ORM 7.2 Query Language Guide](https://docs.hibernate.org/orm/7.2/querylanguage/html_single/)
- [Hibernate ORM 6.6 User Guide — Native SQL](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
- [Hibernate ORM 7.2 Javadocs — NativeQuery](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/query/NativeQuery.html)
- [Jakarta Persistence 3.2 Specification — Query Language and Criteria API](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2)
- [Jakarta Persistence 3.2 API — CriteriaBuilder](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/criteria/criteriabuilder)
- [Jakarta Persistence 3.2 API — SqlResultSetMapping](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/sqlresultsetmapping)
- [Spring Data JPA — Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
- [Spring Data JPA — Specifications](https://docs.spring.io/spring-data/jpa/reference/jpa/specifications.html)
- [Spring Data JPA — Query methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
