# Trade-offs Between Criteria, HQL, and SQL Based on Real-World Complexity

In Java applications using Hibernate, a query requirement often has multiple implementation options: **Criteria API**, **HQL/JPQL**, or **native SQL**. All three can retrieve the exact same dataset, yet development cost, malleability, clarity, database portability, performance control, and maintenance risks differ greatly.

No single tool wins in every scenario:

- **HQL/JPQL** is usually most readable for relatively stable queries, expressed naturally in terms of entities and associations.
- **Criteria API** is especially useful when query structure must be built dynamically from many conditions, combinations, or reusable query specifications.
- **Native SQL** is worth considering when the query is a complex relational problem, requires database-specific features, or demands direct control over SQL and execution plans.

Key rule: **Choose the simplest level of abstraction that still expresses business logic accurately, remains safe, and delivers verifiable performance.** Do not pick Criteria just because you heard "type-safe", and do not pick native SQL for everything assuming "ORM is always slow".

This lesson belongs to the **Criteria and Dynamic Queries** chapter, yet analyzes all three options in the context of Data Persistence, Relational Access, ORM, and Hibernate. We will implement the same order-search feature across approaches, then expand into aggregate reporting, pagination, security, testing, and architectural decisions.

## 1. Three Query Layers and the Questions They Answer

~~~mermaid
flowchart TD
    A["Business requirement"] --> B{"Dynamism and complexity?"}
    B -->|"Fixed / few branches"| C["HQL / JPQL"]
    B -->|"Many composable conditions"| D["Criteria API"]
    B -->|"Specialized SQL report / custom tuning"| E["Native SQL"]
    C --> F["Hibernate ORM + Dialect"]
    D --> F
    E --> G["JDBC / Database SQL"]
    F --> G
    G --> H["Database optimizer"]
    H --> I["Rows or update counts"]
~~~

HQL and Criteria are normally compiled by Hibernate into **SQL** through mappings and the dialect. Native SQL sits closer to the database, though when executed via `EntityManager.createNativeQuery()`, Hibernate/JDBC still manages connections and parameters.

That leads to two frequent misconceptions:

1. **Criteria is not automatically faster than HQL.** When both produce identically structured SQL, performance differences depend far more on SQL, parameters, indexes, results, and the database plan than on Java code style.
2. **Native SQL is not automatically faster than ORM.** A hand-written SQL query can still full-table-scan, lack indexes, paginate improperly, or multiply rows via JOINs.

### 1.1. Quick Comparison

| Criterion | HQL/JPQL | Criteria API | Native SQL |
| --- | --- | --- | --- |
| Expression style | Query language string | Java expression tree | Database SQL |
| Static, readable queries | Usually very strong | Can be verbose | Good when SQL is familiar |
| Many-branch dynamic conditions | Must assemble string/query fragments carefully | Often convenient | Must assemble SQL fragments carefully |
| Type safety | Typed result, though property paths are strings | Stronger with static metamodel; string paths still carry risk | Column names/types usually checked at runtime |
| Entity/association awareness | Direct | Direct | Via physical tables/foreign keys |
| Portability | Standard JPQL is fairly portable; HQL extensions depend on Hibernate | Standard JPA Criteria is fairly portable | Depends on SQL dialect |
| Advanced DB features | Some supported by HQL | Standard JPA Criteria has expression limits; vendor APIs can extend | Most direct |
| Managed entity results | Natural | Natural | Possible to map entities, though requires care |
| DTO projection | Constructor expression | `CriteriaBuilder.construct()` | Manual mapping, configured mapping, or other tools |
| Inspecting final SQL | Needs SQL logging | Needs SQL logging | Closer to code, still inspect plan |
| Code verbosity | Usually short | Can involve boilerplate | Varies by query and mapping |
| DB-specific tuning | Via HQL/dialect or native | Via provider extensions; more limited | Most flexible |
| Injection risk | When concatenating data into strings unsafely | Lower when using parameter APIs; dynamic identifiers still need control | High if concatenating untrusted data/identifiers |
| Best suited for | Stable queries, entity-level logic | Search/filter builders, query composition | Heavy analytics, recursive/DB features, specialized reports |

**"Best" always depends on concrete requirements**: number of filters, sort options, data size, DB portability needs, number of queries to maintain, and team skills.

## 2. Decision Principles Before Writing Code

Before choosing an API, answer six questions:

1. **Is the query structure stable?** Do only parameter values vary, or do WHERE/JOIN/GROUP BY/ORDER BY change based on input?
2. **Is the output an entity or a read model?** Do you need dirty checking, cascades, and managed state, or just a few columns for an API response?
3. **Is this a CRUD/domain query or complex relational analytics?** Finding Orders by status differs from ranking sales and computing cohorts.
4. **How portable must the application be?** One specific database or multiple RDBMSs/JPA providers?
5. **How are load and performance measured?** How many rows, JOINs, SQL round-trips, bytes, latency, locks?
6. **Who will read and modify the query in the future?** Which style is clearest for the development team?

If the requirement is simply:

> Fetch completed orders within a date range, newest first.

HQL is usually the simplest option. If the requirement is:

> 12 optional filters, 4 AND/OR condition groups, access-control rules, 5 sort modes, and joins added only when needed.

Criteria or an abstraction built atop Criteria scales more cleanly. If the requirement is:

> Rank the top 3 products per region by rolling 30-day revenue, using window functions and large summary tables.

Native SQL may be clearer and easier to tune, though modern Hibernate HQL also supports some window/CTE features; compare in practice rather than assuming native is mandatory.

## 3. Running Example: Order Search

We use these entities:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private long version;

    protected PurchaseOrder() {}
}
~~~

~~~java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}
}
~~~

~~~java
public enum OrderStatus {
    DRAFT, PAID, COMPLETED, CANCELLED
}

public enum OrderSort {
    NEWEST, OLDEST, HIGHEST_TOTAL
}
~~~

Admin screen search filter:

~~~java
public record OrderSearchFilter(
    OrderStatus status,
    Long customerId,
    BigDecimal minimumTotal,
    Instant fromInclusive,
    Instant toExclusive,
    OrderSort sort,
    int page,
    int size
) {}
~~~

Result DTO:

~~~java
public record OrderSummaryView(
    Long id,
    String customerName,
    OrderStatus status,
    Instant createdAt,
    BigDecimal totalAmount
) {}
~~~

Requirements:

- Filters with `null` values are omitted from WHERE.
- If `status` is provided, filter by status.
- If `customerId` is provided, filter by customer.
- If `minimumTotal` is provided, filter orders greater than or equal to threshold.
- Time range is **[fromInclusive, toExclusive)** to avoid end-of-day truncation bugs.
- Allow one of the three defined sort modes.
- Return paginated results with a secondary ID sort for stability.

This is a very realistic scenario: the base query has simple relationships, yet **the combination of conditions is dynamic**.

### 3.1. Why Use an Exclusive Upper Bound for Time Ranges?

If you write:

~~~hql
where o.createdAt between :start and :end
~~~

both endpoints are inclusive. When filtering January 1st, manually picking 23:59:59.999 can miss rows with microsecond/nanosecond precision.

A cleaner choice:

~~~hql
where o.createdAt >= :fromInclusive
  and o.createdAt < :toExclusive
~~~

`toExclusive` is the start of the next day in the business timezone, properly converted to `Instant`. This reduces boundary bugs and makes adjacent windows compose cleanly.

## 4. Approach 1: Static HQL for Simple Requirements

If only status and a fixed time window are needed:

~~~java
List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.status = :status
      and o.createdAt >= :from
      and o.createdAt < :to
    order by o.createdAt desc, o.id desc
    """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.COMPLETED)
    .setParameter("from", fromInstant)
    .setParameter("to", toInstant)
    .setMaxResults(50)
    .getResultList();
~~~

Here HQL shines:

- Concise and close to SQL style.
- Explicit entity/property names.
- Named parameters reduce positional binding errors.
- ORM returns managed entities.
- Hibernate dialect emits database-appropriate SQL.

There is no need to use Criteria merely to express a query via Java APIs.

### 4.1. DTO Projection with HQL

If the screen only needs 5 fields, there is no reason to load the full entity:

~~~java
List<OrderSummaryView> rows = em.createQuery("""
    select new com.example.orders.OrderSummaryView(
        o.id,
        c.name,
        o.status,
        o.createdAt,
        o.totalAmount
    )
    from PurchaseOrder o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """, OrderSummaryView.class)
    .setParameter("status", OrderStatus.COMPLETED)
    .setMaxResults(50)
    .getResultList();
~~~

`com.example.orders.OrderSummaryView` is a **hypothetical fully qualified DTO class name**; substitute the real package in your project.

Projection fits read-only APIs and reports. It does not turn the DTO into a managed entity and does not provide dirty checking on the DTO itself.

### 4.2. When a Query Begins Accumulating Optional Filters

A quick shortcut people often write:

~~~hql
where (:status is null or o.status = :status)
  and (:customerId is null or o.customer.id = :customerId)
  and (:minimumTotal is null or o.totalAmount >= :minimumTotal)
~~~

This pattern looks handy because one HQL statement covers every case. Yet it has trade-offs:

- Hibernate/JDBC must handle `null` parameters in `:p is null`, which can trigger type-inference issues on some dialects/drivers.
- `OR` structures can hurt the optimizer or index usage depending on DB and execution plan.
- The query gets long if there are dozens of filters.
- JOINs/filters may remain present even when a branch is unused.
- Complex AND/OR logic becomes hard to read.

Not every query with `OR :param IS NULL` is slow, yet **do not treat it as a free solution for dynamic search**. You can build a WHERE clause containing only the provided filters.

## 5. Approach 2: Dynamic HQL with Controlled Fragments

With a moderate number of filters, you can assemble HQL from **server-controlled fixed fragments**:

~~~java
public List<OrderSummaryView> searchWithHql(
        EntityManager em,
        OrderSearchFilter filter) {

    StringBuilder hql = new StringBuilder("""
        select new com.example.orders.OrderSummaryView(
            o.id, c.name, o.status, o.createdAt, o.totalAmount
        )
        from PurchaseOrder o
        join o.customer c
        where 1 = 1
        """);

    if (filter.status() != null) {
        hql.append(" and o.status = :status");
    }
    if (filter.customerId() != null) {
        hql.append(" and c.id = :customerId");
    }
    if (filter.minimumTotal() != null) {
        hql.append(" and o.totalAmount >= :minimumTotal");
    }
    if (filter.fromInclusive() != null) {
        hql.append(" and o.createdAt >= :from");
    }
    if (filter.toExclusive() != null) {
        hql.append(" and o.createdAt < :to");
    }

    OrderSort sort = filter.sort() == null
        ? OrderSort.NEWEST
        : filter.sort();

    hql.append(switch (sort) {
        case NEWEST -> " order by o.createdAt desc, o.id desc";
        case OLDEST -> " order by o.createdAt asc, o.id asc";
        case HIGHEST_TOTAL ->
            " order by o.totalAmount desc, o.id desc";
    });

    TypedQuery<OrderSummaryView> query =
        em.createQuery(hql.toString(), OrderSummaryView.class);

    if (filter.status() != null) {
        query.setParameter("status", filter.status());
    }
    if (filter.customerId() != null) {
        query.setParameter("customerId", filter.customerId());
    }
    if (filter.minimumTotal() != null) {
        query.setParameter("minimumTotal", filter.minimumTotal());
    }
    if (filter.fromInclusive() != null) {
        query.setParameter("from", filter.fromInclusive());
    }
    if (filter.toExclusive() != null) {
        query.setParameter("to", filter.toExclusive());
    }

    return query
        .setFirstResult(Math.multiplyExact(filter.page(), filter.size()))
        .setMaxResults(filter.size())
        .getResultList();
}
~~~

This example assumes inputs are already validated: `page >= 0`, `1 <= size <= application limit`, `fromInclusive < toExclusive` if both exist. `Math.multiplyExact()` catches int overflow, yet does not replace input validation.

### 5.1. Why Can This Kind of String Assembly Be Safe?

Because **only fixed fragments controlled by application code are appended**, while user values pass through `setParameter()`.

**Never write:**

~~~java
hql.append(" and c.name = '" + userInput + "'");
~~~

That is an injection and escaping vulnerability. Instead:

~~~java
hql.append(" and c.name = :name");
query.setParameter("name", userInput);
~~~

### 5.2. Dynamic ORDER BY Must Use a Whitelist

Never concatenate directly:

~~~java
hql.append(" order by " + request.getParameter("sort"));
~~~

Field names, table names, or keywords in ORDER BY cannot be bound like normal JDBC values. Map input to an enum or whitelist:

~~~java
String orderExpression = switch (sort) {
    case NEWEST -> "o.createdAt desc, o.id desc";
    case OLDEST -> "o.createdAt asc, o.id asc";
    case HIGHEST_TOTAL -> "o.totalAmount desc, o.id desc";
};
~~~

This prevents injection and restricts which fields the API allows sorting on.

### 5.3. When Does an HQL String Builder Become Hard to Maintain?

When a query has:

- Deeply nested AND/OR groups.
- Optional joins across 5–10 associations.
- Subqueries added/omitted depending on filters.
- Predicates reused across screens.
- Multiple projection and summary styles.

Keeping string assembly and matching parameter-binding branches synchronized quickly breaks down. The Criteria API may fit better.

## 6. Approach 3: Criteria API for Many Dynamic Filters

The Jakarta Persistence Criteria API constructs a query expression tree using Java objects rather than an HQL string.

Core components:

| API | Role |
| --- | --- |
| `CriteriaBuilder` | Creates predicates, expressions, aggregates, ordering, and queries |
| `CriteriaQuery<T>` | Declares result type and SELECT structure |
| `Root<T>` | Root entity in FROM |
| `Join<X,Y>` | Association link in FROM |
| `Predicate` | WHERE/HAVING conditional expression |
| `Path<T>` | Attribute path |
| `Order` | ORDER BY expression |
| `TypedQuery<T>` | Binds parameters, sets pagination, executes |

Equivalent example to dynamic HQL:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public List<OrderSummaryView> searchWithCriteria(
        EntityManager em,
        OrderSearchFilter filter) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<OrderSummaryView> cq =
        cb.createQuery(OrderSummaryView.class);

    Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
    Join<PurchaseOrder, Customer> customer =
        order.join("customer", JoinType.INNER);

    List<Predicate> predicates = new ArrayList<>();

    if (filter.status() != null) {
        predicates.add(
            cb.equal(order.get("status"), filter.status()));
    }

    if (filter.customerId() != null) {
        predicates.add(
            cb.equal(customer.get("id"), filter.customerId()));
    }

    if (filter.minimumTotal() != null) {
        Path<BigDecimal> amount = order.get("totalAmount");
        predicates.add(
            cb.greaterThanOrEqualTo(amount, filter.minimumTotal()));
    }

    if (filter.fromInclusive() != null) {
        Path<Instant> createdAt = order.get("createdAt");
        predicates.add(
            cb.greaterThanOrEqualTo(createdAt, filter.fromInclusive()));
    }

    if (filter.toExclusive() != null) {
        Path<Instant> createdAt = order.get("createdAt");
        predicates.add(
            cb.lessThan(createdAt, filter.toExclusive()));
    }

    cq.select(cb.construct(
        OrderSummaryView.class,
        order.get("id"),
        customer.get("name"),
        order.get("status"),
        order.get("createdAt"),
        order.get("totalAmount")
    ));

    cq.where(cb.and(predicates.toArray(new Predicate[0])));

    OrderSort sort = filter.sort() == null
        ? OrderSort.NEWEST
        : filter.sort();

    cq.orderBy(switch (sort) {
        case NEWEST -> List.of(
            cb.desc(order.get("createdAt")),
            cb.desc(order.get("id")));
        case OLDEST -> List.of(
            cb.asc(order.get("createdAt")),
            cb.asc(order.get("id")));
        case HIGHEST_TOTAL -> List.of(
            cb.desc(order.get("totalAmount")),
            cb.desc(order.get("id")));
    });

    TypedQuery<OrderSummaryView> query = em.createQuery(cq);

    return query
        .setFirstResult(Math.multiplyExact(filter.page(), filter.size()))
        .setMaxResults(filter.size())
        .getResultList();
}
~~~

**Notable traits:**

- Each filter is added only when data is present.
- `List<Predicate>` builds WHERE incrementally.
- `cb.and(...)` combines predicates explicitly.
- Sorting selects from an enum—no concatenating client-sent strings.
- `cb.construct()` performs DTO projection.
- SQL table/column names are determined by Hibernate mappings.

Criteria code is often longer than HQL for identical SQL logic. **That is the trade-off for structured query composition.**

### 6.1. Criteria Can Still Use String Property Names

The example contains:

~~~java
order.get("totalAmount")
~~~

If the Java field changes from `totalAmount` to `amount` and the string is missed, the compiler may not catch it; errors appear when building or executing the query.

Hence "Criteria is always compile-time type-safe" is an overstatement. To gain real compile-time type safety, use the **JPA static metamodel**.

### 6.2. Static Metamodel

An annotation processor can generate classes shaped like:

~~~java
@StaticMetamodel(PurchaseOrder.class)
public abstract class PurchaseOrder_ {
    public static volatile SingularAttribute<PurchaseOrder, Long> id;
    public static volatile SingularAttribute<PurchaseOrder, BigDecimal>
        totalAmount;
    // Other attributes generated by the processor.
}
~~~

This is an **illustrative form** of the generated metamodel; never hand-write `PurchaseOrder_` for normal applications.

When the processor generates the metamodel, Criteria can use:

~~~java
Path<BigDecimal> amount = order.get(PurchaseOrder_.totalAmount);

predicates.add(
    cb.greaterThanOrEqualTo(amount, filter.minimumTotal()));
~~~

If the property name changes and the metamodel regenerates properly, code referencing the old constant fails to compile. This makes refactoring safer than string-based paths.

### 6.3. Type Safety Does Not Replace Logic Testing

The static metamodel catches many attribute/type errors at compile time. It does not prove:

- Predicates used `AND` instead of `OR`.
- Join types preserve optional rows.
- Queries do not multiply rows via to-many associations.
- Tenant/authorization filters were added.
- Pagination and count queries match.

Criteria is type-safe over **parts of query structure**, not business correctness.

## 7. The Real Reason Criteria Pays Off: Composability

Criteria's primary value is not turning:

~~~hql
where o.status = :status
~~~

into:

~~~java
cb.equal(root.get("status"), status)
~~~

but **reusing predicate logic** across multiple dynamic queries.

Helper example:

~~~java
private static List<Predicate> buildOrderPredicates(
        CriteriaBuilder cb,
        Root<PurchaseOrder> order,
        OrderSearchFilter filter) {

    List<Predicate> predicates = new ArrayList<>();

    if (filter.status() != null) {
        predicates.add(
            cb.equal(order.get("status"), filter.status()));
    }

    if (filter.minimumTotal() != null) {
        Path<BigDecimal> amount = order.get("totalAmount");
        predicates.add(
            cb.greaterThanOrEqualTo(amount, filter.minimumTotal()));
    }

    if (filter.fromInclusive() != null) {
        Path<Instant> createdAt = order.get("createdAt");
        predicates.add(
            cb.greaterThanOrEqualTo(createdAt, filter.fromInclusive()));
    }

    if (filter.toExclusive() != null) {
        Path<Instant> createdAt = order.get("createdAt");
        predicates.add(
            cb.lessThan(createdAt, filter.toExclusive()));
    }

    if (filter.customerId() != null) {
        predicates.add(cb.equal(
            order.get("customer").get("id"), filter.customerId()));
    }

    return predicates;
}
~~~

Then both the list query and count query can call the same **predicate-building function**, while rebuilding predicates on **each `CriteriaQuery`'s own Root**.

### 7.1. Why Not Reuse Predicate Objects Between Two CriteriaQueries?

A `Predicate` typically references `Path` and `Root` instances belonging to one query tree. Copying the same predicate object from a list query to a count query with a different root can produce paths outside the target query or cause unexpected SQL/exceptions.

**Reuse the predicate-building recipe, never reuse Predicate instances bound to a different Root.**

This is an essential rule when writing generic Criteria builders.

### 7.2. Complex AND/OR Groups

Example requirement:

> Orders with status COMPLETED, and (total >= 1 million **or** customer ID in the VIP group).

Criteria expresses the structure clearly:

~~~java
Predicate isCompleted =
    cb.equal(order.get("status"), OrderStatus.COMPLETED);

Predicate isHighValue =
    cb.ge(order.<BigDecimal>get("totalAmount"),
          new BigDecimal("1000000"));

Predicate isVip =
    order.get("customer").get("id").in(vipCustomerIds);

Predicate combined = cb.and(
    isCompleted,
    cb.or(isHighValue, isVip)
);
~~~

`cb.ge(...)` targets numeric expressions; `cb.greaterThanOrEqualTo(...)` also works for comparable types. For an empty VIP list, define semantics and handle it explicitly to avoid non-portable `IN ()` SQL.

Reading this Java structure can be clearer than concatenating many HQL string branches, especially when predicate groups are built from independent components.

### 7.3. Reusable Query Fragments Should Carry Domain Meaning

Do not just build generic helpers like `addStringFilter(...)` and wire everything together blindly. Truly useful predicates carry domain names:

- `visibleToTenant(tenantId)`
- `hasStatus(status)`
- `createdWithin(from, to)`
- `hasPaidInvoice()`
- `matchesAllowedCustomerIds(ids)`

Domain naming aids security and business reviews while reducing the chance of omitting a filter.

## 8. Count Queries for Pagination: Where Criteria Often Breaks

When the UI needs `Page<OrderSummaryView>`, you usually need:

1. A query fetching the page rows.
2. A `COUNT` query for matching root entities.

With Criteria, build a dedicated count query:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> root =
    countQuery.from(PurchaseOrder.class);

List<Predicate> predicates =
    buildOrderPredicates(cb, root, filter);

countQuery.select(cb.count(root));
countQuery.where(cb.and(
    predicates.toArray(new Predicate[0])
));

Long total = em.createQuery(countQuery)
    .getSingleResult();
~~~

**Crucial point:** never copy fetch joins, projections, or ORDER BY from the content query into the count query.

### 8.1. Count Queries Do Not Need Collection Fetches

Do not write:

~~~java
root.fetch("lines", JoinType.LEFT);
countQuery.select(cb.count(root));
~~~

Fetch joins initialize associations for returned entities. A count query does not return root entities to consume fetched associations, so fetch joins in count queries are usually invalid or bloat SQL.

### 8.2. To-Many Joins Can Overcount

Suppose an Order has 4 lines. When a count query JOINs `o.lines`, one Order produces 4 rows. If the goal is counting **Orders**, not line items, you may need:

~~~java
countQuery.select(cb.countDistinct(root));
~~~

Or rewrite the filter with `EXISTS` to avoid multiplying root rows.

### 8.3. Count Queries May Need No Joins at All

If filters only touch status, customerId, amount, and date, the ORM can express conditions directly on the orders table or only required joins. Never add a `lines` join just because the page DTO shows line counts or the screen will render that collection later.

### 8.4. Page vs. Slice

If the UI only needs to know whether a next page exists, loading `pageSize + 1` rows and returning a `Slice` avoids an expensive COUNT. If total page count, total elements, or direct page jumping is required, COUNT remains necessary.

That is an **API/product decision**, not merely an HQL vs. Criteria decision.

## 9. EXISTS Instead of JOIN for Many To-Many Filters

Requirement: find Orders having at least one line item with quantity >= 10.

HQL using EXISTS:

~~~hql
select o
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o
      and l.quantity >= :minimumQuantity
)
~~~

`EXISTS` clearly expresses "at least one line exists". It avoids multiplying root Orders by matching `OrderLine` counts.

Equivalent Criteria:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Integer> sq = cq.subquery(Integer.class);
Root<OrderLine> line = sq.from(OrderLine.class);

sq.select(cb.literal(1));
sq.where(
    cb.equal(line.get("order"), order),
    cb.ge(line.get("quantity"), minimumQuantity)
);

cq.select(order).where(cb.exists(sq));

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
~~~

Semantically, both act as semi-join filters. However, the SQL optimizer may choose different execution strategies. Inspect SQL and execution plans rather than assuming EXISTS is always faster than JOIN + DISTINCT.

### 9.1. When a Query Has Multiple EXISTS Clauses

If a form has multiple filters like "has at least one X", "has no Y", "has event Z after date D", Criteria builders make optional subqueries easy to compose. Yet code complexity grows substantially; split into domain helpers and test each predicate.

### 9.2. NOT EXISTS for Absence

HQL:

~~~hql
select o
from PurchaseOrder o
where not exists (
    select 1
    from OrderLine l
    where l.order = o
)
~~~

often expresses "Orders with no line items" more cleanly than `LEFT JOIN + IS NULL` tricks in complex queries. Either can be valid depending on mappings and conditions; pick the one whose semantics are easiest to prove.

## 10. Spring Data JPA Specification: Making Criteria More Reusable

If the application uses Spring Data JPA, `Specification<T>` is a Criteria-based abstraction.

Repository:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {
}
~~~

Specifications:

~~~java
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecs {

    private OrderSpecs() {}

    public static Specification<PurchaseOrder> statusIs(
            OrderStatus status) {

        return (root, query, cb) ->
            status == null
                ? cb.conjunction()
                : cb.equal(root.get("status"), status);
    }

    public static Specification<PurchaseOrder> totalAtLeast(
            BigDecimal minimum) {

        return (root, query, cb) ->
            minimum == null
                ? cb.conjunction()
                : cb.greaterThanOrEqualTo(
                    root.<BigDecimal>get("totalAmount"), minimum);
    }
}
~~~

Usage:

~~~java
Specification<PurchaseOrder> spec =
    OrderSpecs.statusIs(filter.status())
        .and(OrderSpecs.totalAtLeast(filter.minimumTotal()));

Pageable pageable = PageRequest.of(
    filter.page(),
    filter.size(),
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<PurchaseOrder> page =
    orderRepository.findAll(spec, pageable);
~~~

`Pageable` and `PageRequest` belong to Spring Data, not standard JPA. This snippet shows only two filters to illustrate composition; additional filters follow the same `Specification` pattern.

### 10.1. Why Are Specifications Useful?

They let teams reuse domain predicates across repository queries and eliminate HQL string concatenation. Teams can build a small, composable, independently testable filter library.

### 10.2. Do Not Unconditionally Put Fetch Joins in Every Specification

A common anti-pattern:

~~~java
return (root, query, cb) -> {
    root.fetch("lines", JoinType.LEFT);
    return cb.equal(root.get("status"), status);
};
~~~

Because Spring Data can run the specification in both the count query and content query, a fetch join like this can cause the count query to fail or miscount. Furthermore, collection fetch joins with pagination can trigger in-memory pagination.

Separate **predicate specifications** from **fetch plans**. Use entity graphs or custom repository queries when fetching is required, and verify how pagination behaves.

### 10.3. Specifications Do Not Solve Every Projection

`JpaSpecificationExecutor` supports entity queries and some fluent projections depending on Spring Data version, yet complex DTOs, grouping, multi-expression selects, or DB-specific SQL are often clearer in custom repositories using Criteria, HQL, or native SQL.

Do not force every report into a giant `Specification<PurchaseOrder>` solely to stick to one abstraction.

## 11. Approach 4: Native SQL for the Same Filters

Native SQL uses **table names and column names**. With the illustrative schema:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP,
    total_amount DECIMAL(19,2),
    version BIGINT
);

CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);
~~~

The search SQL could be:

~~~sql
SELECT
    o.id,
    c.name AS customer_name,
    o.status,
    o.created_at,
    o.total_amount
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = :status
  AND o.total_amount >= :minimumTotal
ORDER BY o.created_at DESC, o.id DESC
~~~

This SQL needs no ORM to express the JOIN and directly exposes physical columns, indexes, and structure.

### 11.1. Safe Dynamic Native SQL

Example returning matching IDs via a JPA native query:

~~~java
public List<Long> findOrderIdsNative(
        EntityManager em,
        OrderSearchFilter filter) {

    StringBuilder sql = new StringBuilder("""
        select o.id
        from purchase_orders o
        where 1 = 1
        """);

    if (filter.status() != null) {
        sql.append(" and o.status = :status");
    }
    if (filter.minimumTotal() != null) {
        sql.append(" and o.total_amount >= :minimumTotal");
    }
    if (filter.customerId() != null) {
        sql.append(" and o.customer_id = :customerId");
    }
    if (filter.fromInclusive() != null) {
        sql.append(" and o.created_at >= :from");
    }
    if (filter.toExclusive() != null) {
        sql.append(" and o.created_at < :to");
    }

    OrderSort sort = filter.sort() == null
        ? OrderSort.NEWEST : filter.sort();

    sql.append(switch (sort) {
        case NEWEST -> " order by o.created_at desc, o.id desc";
        case OLDEST -> " order by o.created_at asc, o.id asc";
        case HIGHEST_TOTAL ->
            " order by o.total_amount desc, o.id desc";
    });

    Query q = em.createNativeQuery(sql.toString());

    if (filter.status() != null) {
        q.setParameter("status", filter.status().name());
    }
    if (filter.minimumTotal() != null) {
        q.setParameter("minimumTotal", filter.minimumTotal());
    }
    if (filter.customerId() != null) {
        q.setParameter("customerId", filter.customerId());
    }
    if (filter.fromInclusive() != null) {
        q.setParameter("from", filter.fromInclusive());
    }
    if (filter.toExclusive() != null) {
        q.setParameter("to", filter.toExclusive());
    }

    q.setFirstResult(Math.multiplyExact(filter.page(), filter.size()));
    q.setMaxResults(filter.size());

    return q.getResultStream()
        .map(value -> ((Number) value).longValue())
        .toList();
}
~~~

This example **returns only IDs** to avoid verbose mapping of five columns across JDBC types. In real code, native queries can return `Object[]`, DTO mappings/`@SqlResultSetMapping`, or mapped entities per the API.

Things to verify:

- `OrderStatus` is mapped with `EnumType.STRING`, so the native query binds `name()`. If the schema uses ordinals or custom converters, adjust accordingly.
- SQL/JDBC types for `Instant` depend on mapping and database; test against the real DB.
- Portability of native parameters and pagination depends on provider/dialect.
- Every appended SQL fragment is server-defined, while values pass through bound parameters.
- Never concatenate raw ORDER BY clauses from clients.

### 11.2. Is Native SQL Worth It Here?

For these simple filters, HQL/Criteria usually saves effort because you avoid repeating table/column names and type conversions. Native SQL becomes compelling when:

- The query needs DB-specific functions or index hints.
- Output is an aggregate report or projection needing no entities.
- DBAs and developers tune the SQL directly.
- ORM-generated SQL has a verified limitation.
- You need an SQL feature not cleanly expressible or supported in HQL/Criteria in the current stack.

**The existence of native SQL is an engineering option, not proof that an ORM is unsuitable.**

## 12. A Harder Problem: Top-N per Group

Requirement:

> For each customer, fetch up to the three most recent completed orders in the past 30 days.

This is a **top-N per group** problem. SQL using a window function can be very clean:

~~~sql
WITH ranked AS (
    SELECT
        o.id,
        o.customer_id,
        o.created_at,
        o.total_amount,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.created_at DESC, o.id DESC
        ) AS rn
    FROM purchase_orders o
    WHERE o.status = :status
      AND o.created_at >= :from
)
SELECT r.id, r.customer_id, r.created_at, r.total_amount
FROM ranked r
WHERE r.rn <= :perCustomer
ORDER BY r.customer_id, r.rn;
~~~

Advantages:

- Clear per-customer ranking logic.
- Uses the SQL feature designed for the problem.
- Easy to run through database EXPLAIN.
- Avoids building an entity graph and filtering in Java.

Hibernate HQL 6.x supports certain CTE/window functions on compatible dialects, so **never claim native SQL is the only option**. Still, if the team standardizes on one database and SQL is the shortest, most tunable expression, a native query makes sense.

### 12.1. Why Standard Criteria May Not Be the Best Fit Here

Standard JPA Criteria has expression limitations for windows/CTEs depending on the Jakarta Persistence version. You can use Hibernate-specific Criteria extensions or other libraries, though the resulting code may be harder to read than the original SQL.

If you find yourself writing a hundred-line Criteria tree just to express a readable 20-line CTE, reconsider the abstraction level.

### 12.2. When Is Advanced HQL the Sweet Spot?

If the same window query is well supported by your Hibernate HQL version, you can write it using entity/property names and let the dialect emit SQL. That aids schema refactoring and result mapping, though it remains tied to Hibernate HQL extensions and database capabilities.

Compare three things:

1. Is the query clear?
2. Is the SQL Hibernate generates accurate, efficient, and explainable?
3. Does the project accept the Hibernate/dialect dependency?

### 12.3. Native SQL and DB-Specific Features Are Intentional Choices

If you use `DATE_TRUNC`, JSONB operators, `DISTINCT ON`, or DB-specific index hints, document the database product/version and run integration tests on that DB. Never describe that query as portable SQL across all RDBMSs.

## 13. Development Cost vs. Execution Cost

A query tool with fewer lines of code does not automatically have better runtime performance. Conversely, a hyper-optimized yet cryptic query can cost far more to maintain.

Evaluate trade-offs across four axes:

| Axis | What to Evaluate |
| --- | --- |
| Clarity | Can readers understand the filters, joins, grouping, and sorting? |
| Flexibility | Does adding a new filter require editing many places and increasing risk? |
| Runtime cost | SQL statements, round-trips, rows, bytes, CPU, IO, locks |
| Maintainability | Mapping/schema refactoring, Hibernate/DB upgrades, testing |

Examples:

- 12 lines of HQL producing 2 SELECTs can beat 80 lines of Criteria when filters are static.
- 150 lines of Criteria composing 20 independently testable filters can beat 40 variants of HQL strings.
- 30 lines of SQL with window functions can beat 300 lines of Java grouping and ranking entities in memory.

Never judge a query solely by **Java line count** or **SQL round-trip count**.

## 14. Performance: Generated SQL Is What Must Be Measured

HQL and Criteria are both translated to SQL by Hibernate; native SQL is also optimized and executed by the database. Measurement must focus on the final SQL, not just the Java code.

Enable development logging in Hibernate 6:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE

spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true
~~~

`org.hibernate.orm.jdbc.bind` can log sensitive parameter values; **never leave TRACE enabled indiscriminately in production**.

### 14.1. What Should You Check?

- Does the SQL contain any unexpected JOINs?
- Can predicates use the right indexes/columns?
- Does pagination execute in SQL or in memory?
- Is there N+1 from lazy loading after the query?
- Is there a Cartesian product from fetching multiple to-many collections?
- Is ORDER BY deterministic?
- Do aggregates overcount due to JOINs?
- Is the count query more expensive than the content query?
- Does SQL fetch unnecessary columns or LOBs?
- Does the database choose a reasonable execution plan?

### 14.2. Criteria and HQL Producing Identical SQL: No Magic

Criteria:

~~~java
cb.equal(root.get("status"), OrderStatus.COMPLETED)
~~~

and HQL:

~~~hql
where o.status = :status
~~~

can emit the exact same SQL predicate. When mappings, fetch plans, bound values, and final SQL are identical, database query speed is normally on the same order. Choose based on maintainability and query structure rather than expecting Criteria to improve index usage on its own.

### 14.3. EXPLAIN on a Real Database

On PostgreSQL, you can run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, o.created_at
FROM purchase_orders o
WHERE o.status = 'COMPLETED'
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
~~~

`EXPLAIN ANALYZE` on PostgreSQL executes the query to gather actual metrics. For DML, that modifies data; never run it carelessly in production.

Check actual rows, index scans, sorts, join strategies, buffer reads, and execution time on production-like data. Clean-looking SQL can still be slow if indexes are missing.

### 14.4. Hibernate Statistics Helps Count Statements

Hibernate `SessionFactory.getStatistics()` reports prepared statement counts, entity loads, collection fetches, and cache activity. However, statistics are normally SessionFactory-scoped and not isolated per request; control interference when tests run in parallel.

`StatementInspector` can capture SQL templates. When DB execution time is needed, pair with metrics/tracing and a DB profiler.

## 15. N+1, Fetch Joins, and DTOs Are Independent of the Query API

An HQL, Criteria, or native query is only the starting point. Once Hibernate returns managed entities, code may access lazy associations and fire extra SQL.

Example:

~~~java
List<PurchaseOrder> orders = em.createQuery("""
    select o from PurchaseOrder o
    where o.status = :status
    """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.COMPLETED)
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

If Customer is lazy-loaded without caching or batching, extra SELECTs can fire. Swapping HQL for Criteria while returning the exact same root entities **will not fix N+1 automatically**.

Remedies:

- `join fetch` for a genuinely needed to-one association.
- DTO projection selecting only required fields.
- An `EntityGraph` suited to the screen.
- Batch fetching or subselect for collections.
- Split queries to avoid joining multiple collections across each other.

### 15.1. Join Does Not Equal Fetch

In HQL:

~~~hql
join o.customer c
~~~

is a join for conditions/projections; it does not necessarily initialize `o.customer` on returned entities. In Criteria, `root.join()` differs from `root.fetch()` in fetching intent.

Distinguish query joins from fetch plans, particularly when returning managed entities.

### 15.2. Multiple Collection Fetch Joins

If an Order has 10 lines and 8 tags, fetch-joining both simultaneously produces roughly 80 SQL row combinations. With two bags, Hibernate may throw `MultipleBagFetchException` depending on mappings.

Criteria cannot avoid this if it generates the same join plan. Native SQL self-joining cannot avoid the Cartesian product either. Change how data is retrieved, not just the query API.

## 16. Dynamic Sorting: Security and Consistency

Dynamic sorting is a common injection vector in HQL/SQL string builders, and an area where Criteria's structured API has an advantage.

### 16.1. You Cannot Bind a Column Name as a Value

Semantically invalid:

~~~sql
ORDER BY :columnName
~~~

Bound parameters represent literal values, **not column identifiers** that alter query structure in the database.

### 16.2. Mandatory Whitelist for SQL and HQL

~~~java
String sortSql = switch (filter.sort()) {
    case NEWEST -> "o.created_at desc, o.id desc";
    case OLDEST -> "o.created_at asc, o.id asc";
    case HIGHEST_TOTAL -> "o.total_amount desc, o.id desc";
};
~~~

Appending `sortSql` into SQL is safe because it comes from fixed server branches, not raw user input.

### 16.3. Criteria Does Not Exempt You from Authorization

Even when using:

~~~java
cb.desc(root.get(sortField))
~~~

if `sortField` comes from the client, it can expose unauthorized attributes or cause errors. Still whitelist permitted sort fields, especially when the API touches sensitive data.

### 16.4. ID Tie-Breaker

If multiple Orders share the same `createdAt` or `totalAmount`, adding `id` to ORDER BY stabilizes pagination. If data changes continuously across page requests, offset pagination can still skip or duplicate rows; keyset pagination may be needed depending on the use case.

## 17. Text Search and LIKE Escaping

A filter finding customer names containing a user-entered string might use:

~~~hql
where lower(c.name) like :namePattern
~~~

Parameter binding prevents injection, yet **`%`** and **`_`** in SQL LIKE remain wildcards, not literal characters.

If you need literal matching of `%` or `_`, escape wildcards per the database/dialect.

Java helper example:

~~~java
static String escapeLike(String input) {
    return input
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_");
}
~~~

Criteria has the `like(..., char escapeChar)` overload:

~~~java
String normalized = userInput.toLowerCase(Locale.ROOT);
String pattern = "%" + escapeLike(normalized) + "%";

Predicate nameMatch = cb.like(
    cb.lower(customer.get("name")),
    pattern,
    '\\'
);
~~~

This escaping assumes `\` as the escape character; test Hibernate's generated SQL and compatibility on your target database.

Also, `lower(column)` can affect regular index usage. Depending on the DB, consider a functional index, case-insensitive collation/type, or full-text search.

### 17.1. Complex Text Search Does Not Always Belong in Criteria

If you need relevance ranking, stemming, language tokenization, or full-text indexing, database-specific features or a search engine fit better than `LIKE '%...%'` via Criteria.

**Do not force full-text search into Criteria merely because it is a "dynamic query".** Data characteristics and indexing capabilities should decide.

## 18. Null Semantics: A Logic Trap Shared by All Three Approaches

SQL uses three-valued logic: TRUE, FALSE, and UNKNOWN. Comparing:

~~~sql
column = NULL
~~~

is not equivalent to:

~~~sql
column IS NULL
~~~

In HQL:

~~~hql
where o.customer is null
~~~

In Criteria:

~~~java
cb.isNull(root.get("customer"))
~~~

In native SQL:

~~~sql
where o.customer_id is null
~~~

Because `PurchaseOrder.customer` was declared `optional=false`, null is invalid for that mapping; this serves as a general example for optional associations.

### 18.1. A Null Filter Can Mean Two Things

A request filter field `status = null` can mean either:

1. **Do not filter by status**, or
2. **Find rows where status is NULL**.

These are two distinct meanings. In our example filter, we chose meaning 1. If the API needs meaning 2, represent states explicitly—such as `UNSPECIFIED / IS_NULL / EQUAL(value)`—instead of overloading `null`.

### 18.2. IN with Empty Collections

If a filter holds an empty list of allowed customer IDs:

~~~hql
where o.customer.id in :ids
~~~

business logic usually expects **0 rows**, not dropping the filter and showing all orders. Never let an empty list accidentally bypass an authorization constraint.

Handle `ids.isEmpty()` before execution or emit an always-false predicate such as `cb.disjunction()` in Criteria, depending on your API.

### 18.3. Optional Values and Joins

A `LEFT JOIN` combined with a right-side condition in `WHERE` can drop rows lacking the association, making results act like an inner join.

Example:

~~~hql
select o
from PurchaseOrder o
left join o.lines l
where l.quantity >= :minimum
~~~

The WHERE condition drops Orders without lines. If line-less Orders must be retained, change the JOIN/filter logic. No query language automatically fixes this semantic bug.

## 19. Tenant/Authorization Filters: Never "Optional"

User-submitted search filters can have optional status, amount, and date fields. However, `tenantId`/authorization constraints must be applied **mandatorily** per access rights, never controlled by the client.

HQL example:

~~~hql
select o
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.status = :status
~~~

Criteria:

~~~java
predicates.add(
    cb.equal(root.get("tenantId"), authenticatedTenantId));
~~~

Native SQL:

~~~sql
where o.tenant_id = :tenantId
~~~

Never wrap it in `if (tenantId != null)` where the tenant filter could disappear if a caller forgets it or a client tampers with the request.

### 19.1. Security Is Not Just SQL Injection

Even parameterized queries can leak data if:

- The tenant predicate is missing.
- The query JOINs across associations outside the tenant.
- The count query drops permission filters.
- Subqueries/CTEs fail to enforce proper scope.
- The API lets clients sort/filter on sensitive fields.
- Native SQL skips soft-delete or row-level security policies.

Security constraints must be verified across **every query branch**, including content/count queries, reporting, and bulk DML.

### 19.2. ORM Filters or RLS?

Hibernate filters or database row-level security (RLS) can help, yet each has scope, lifecycle, and SQL path nuances to manage. Never assume a custom native query automatically inherits every ORM filter, or that RLS is enabled on every connection by default.

Security policies require integration tests against a real database.

## 20. Portability: JPQL, HQL Extensions, and SQL Dialects

"Works in Hibernate" does not automatically equal "JPA portable".

### 20.1. Standard JPQL

A simple query like:

~~~hql
select o
from PurchaseOrder o
where o.status = :status
~~~

is standard JPQL and reasonably portable across JPA providers. Even then, mappings, column types, collations, and generated SQL still vary by database.

### 20.2. Hibernate HQL Extensions

Hibernate 6.x releases support advanced syntax beyond traditional JPQL, such as CTEs/recursive CTEs, window functions, set operations, and other version-specific expressions.

Using extensions can make great sense, while introducing dependencies on:

- Hibernate ORM version.
- HQL parser/semantics.
- Dialect translation.
- Database capabilities.

For example, a recursive CTE will not run if the database lacks recursion support, even if the HQL parser accepts the syntax.

### 20.3. Native SQL and Vendor Features

Native SQL can leverage PostgreSQL `DISTINCT ON`, JSONB, partial indexes, or vendor-specific locking clauses. That is a deliberate database dependency.

If a product runs exclusively on PostgreSQL and the team accepts that commitment, using vendor features is completely fine—just document the required DB version, write integration tests, and plan for upgrades.

### 20.4. Is Criteria Completely Portable?

No. Standard JPA Criteria expresses query structure more portably than proprietary extensions, yet:

- Functions passed to `cb.function(...)` can be DB-specific.
- Hibernate-specific mappings still affect SQL.
- SQL NULL, timezone, and collation semantics vary.
- Native entity types or custom JDBC types can depend on the dialect.
- Hibernate Criteria extensions are not portable Jakarta Persistence APIs.

**A type-safe API does not guarantee portable SQL behavior.**

## 21. Bulk UPDATE/DELETE: A Separate Trade-off

Sometimes the requirement is not searching, but changing state in bulk:

> Cancel all DRAFT orders older than 90 days.

HQL bulk DML:

~~~java
int updated = em.createQuery("""
    update PurchaseOrder o
    set o.status = :cancelled
    where o.status = :draft
      and o.createdAt < :cutoff
    """)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .setParameter("draft", OrderStatus.DRAFT)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

Criteria Update:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root = update.from(PurchaseOrder.class);

update.set("status", OrderStatus.CANCELLED);
update.where(
    cb.equal(root.get("status"), OrderStatus.DRAFT),
    cb.lessThan(root.<Instant>get("createdAt"), cutoff)
);

int affected = em.createQuery(update).executeUpdate();
~~~

Native SQL:

~~~sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE status = 'DRAFT'
  AND created_at < :cutoff;
~~~

All three work for bulk operations. Yet **none of them turns bulk DML into per-entity lifecycle updates**.

### 21.1. Bulk DML Bypasses Certain ORM Lifecycle Semantics

With bulk HQL/Criteria/native DML:

- Does not run per-entity dirty checking like setters + flush.
- Does not by default fire per-entity lifecycle callbacks.
- May not automatically increment/check `@Version` like Hibernate-managed entity updates.
- Existing managed instances in the persistence context can become stale.
- Can bypass object-graph cascade operations.
- Requires explicit handling of permissions and tenant constraints.

If business rules reside in entity methods or callbacks, bulk DML can bypass them. Use bulk DML where appropriate and enforce transaction/row-count checks.

### 21.2. Controlling the Persistence Context

After a bulk update, you may need `em.clear()` or to refresh affected entities depending on scope. Before bulk DML, you may need `em.flush()` to synchronize pending changes. Remember that `clear()` detaches **all managed entities** in the context and can lose unflushed edits if called at the wrong time.

### 21.3. Native SQL Shines for Complex Set-Based Logic

If a bulk operation spans multiple tables, CTEs, returning clauses, or DB-specific locking behavior, native SQL can be clearer. Even then, semantic correctness and transaction isolation remain paramount—not merely minimizing Java code.

## 22. Choose DTO vs. Entity Before Choosing a Query Language

A common mistake is starting with:

> Should I use Criteria or HQL?

when the first question should be:

> Does this screen need a **managed entity** or just data to read?

### 22.1. When Managed Entities Are Needed

Choose a query returning `PurchaseOrder` if you need to:

- Execute domain methods and flush.
- Rely on dirty checking.
- Coordinate aggregate lifecycle.
- Lock entities.
- Traverse relationships inside the transaction.

HQL/Criteria easily returns managed entities. Native SQL can map entities too, though schema/result mapping requires care.

### 22.2. When Read-Only Projections Fit Best

If a list view only shows ID, customer name, status, createdAt, and amount, consider a DTO projection. Across HQL, Criteria, and native SQL, fetching only needed columns reduces:

- JDBC bytes transferred.
- Object allocation.
- Association hydration.
- Unintended lazy loading.
- Object-graph serialization overhead.

### 22.3. Returning Entities Directly as JSON Is a Separate Decision

If a controller serializes an entity graph, lazy getters may be accessed outside the transaction, throwing `LazyInitializationException` or triggering N+1 if Open Session in View is enabled. Mapping to DTOs inside the transaction gives cleaner control over the API payload.

## 23. Query Complexity and Thresholds for Switching Approaches

You can use a qualitative scale:

<escape>**Level 1 — Simple, stable query**</escape>

~~~hql
select o from PurchaseOrder o
where o.status = :status
~~~

**Preference:** HQL/JPQL or repository-derived query. Criteria usually adds needless boilerplate.

<escape>**Level 2 — A few optional filters**</escape>

Status, date range, customer ID, minimum amount. **Preference:** controlled dynamic HQL fragments or Criteria. Pick whichever the team reads and tests most easily.

<escape>**Level 3 — Many reusable predicates**</escape>

Advanced search, multi-tenant visibility, multiple AND/OR groups, EXISTS subqueries. **Preference:** Criteria/Specifications or an equivalent query builder, factored by domain.

<escape>**Level 4 — Complex aggregate reports**</escape>

Grouped aggregates, ranking, top-N, windows, CTEs. **Preference:** compare advanced HQL and native SQL; standard Criteria can become verbose and hard to read.

<escape>**Level 5 — DB-specific features or performance-critical SQL**</escape>

JSONB, full-text, native CTE strategies, specialized indexing/locking hints. **Preference:** native SQL or intentional Hibernate extensions, tested against the target DB.

This scale is not a rigid rule. A team with a clean reusable Criteria DSL can handle Level 4 smoothly; a SQL-savvy team may write native reporting starting at Level 2 if the architecture uses dedicated read models. Judge by your tooling and real operational strengths.

## 24. When Does Criteria Become a Burden?

Criteria hurts readability when:

- A simple query stretches across dozens of Java lines.
- Helpers take too many `Root<?>`, `Join<?,?>`, and generic parameters.
- DTO results must be hand-assembled with deeply nested `cb.construct()` calls.
- Authors use raw types or unchecked casts to "fight" the compiler.
- Dynamic queries are assembled through an overly generic abstraction that obscures SQL semantics.
- Every field name remains a string, yielding little static-metamodel benefit.
- Debugging looks only at the Java object tree without inspecting final SQL.

The warning sign is when **the query is harder to prove correct** than if written in HQL or SQL.

### 24.1. Do Not Build an "Universal Query Framework" Too Early

A generic filter builder accepting arbitrary JSON ASTs from clients can let users construct nearly any JOIN, function, and ORDER BY. That brings security risks, unbounded query costs, and data leakage.

Expose only fields, operators, and join paths that serve real business needs. Enforce explicit whitelists and limits.

### 24.2. Complexity Is Not Just Filter Count

You can have 15 filters that are all `AND equals` on one table—Criteria handles that easily. Conversely, a single requirement like "top 1 event per account, including ties" can demand complex window/ranking logic.

Distinguish **number of composable branches** from **relational/mathematical complexity of the query**.

## 25. When Does HQL Become a Burden?

HQL becomes hard to maintain when:

- The same query is copy-pasted into dozens of variants.
- String builders accumulate `if/else` blocks appending WHERE/JOIN/ORDER BY.
- Parameter names are maintained in two places and drift out of sync.
- AND/OR groups are not parenthesized consistently.
- Dynamic join aliases depend on fragment-append order.
- Access-control logic is duplicated across queries and easily forgotten.
- Positional parameters are used on continually changing queries.
- A thousand-character HQL string packed with vendor extensions becomes harder to read than SQL.

At that point, switch to Criteria for composition or split into separate repository methods/use cases.

### 25.1. Do Not Embed Complex Business Rules Inside HQL Strings

If a rule like `mayViewOrder` contains nuanced authorization logic, provide an explicit helper or service supplying clear predicates/parameters. Never scatter SQL/HQL strings across controllers.

### 25.2. Fixed Queries Sometimes Beat "Hyper-Dynamic" Queries

If there are only three clear search modes, writing three separate HQL queries can be easier to read and test than one general query builder with dozens of optional branches.

## 26. When Does Native SQL Become a Burden?

Native SQL gets expensive when:

- Schemas frequently rename tables/columns.
- The application must support multiple RDBMSs.
- Result mapping is complex or drivers return unexpected types.
- ORM-layer filter/tenant/soft-delete policies must be re-applied manually.
- Entity lifecycle/versioning/cascades must be preserved.
- Queries rely on vendor-specific syntax without integration tests.
- You have to maintain SQL across multiple dialects and keep them aligned.

Therefore, isolate critical native SQL **behind an interface/repository adapter**.

Example:

~~~java
public interface OrderReportPort {
    List<CustomerRevenueRow> topCustomers(
        Instant fromInclusive,
        Instant toExclusive,
        int limit
    );
}
~~~

A PostgreSQL implementation can encapsulate custom SQL while the service knows only the data contract. If you switch databases, the blast radius is clear.

## 27. Testing Dynamic Queries by Combinations, Not One Happy Path

A Criteria builder with many filters can fail on rare combinations. Tests should include:

| Scenario | What to Verify |
| --- | --- |
| No optional filters | Returns permitted records only; no cross-tenant leakage |
| Status only | Exact status match |
| minimumTotal only | No orders below threshold |
| From and to | Exact `[from, to)` interval, no boundary overlap |
| Status + amount + date combined | All predicates applied with AND |
| Empty ID list | Does not accidentally bypass permission filter |
| Nonexistent customer | Empty result, no unexpected exception |
| Each sort mode | Correct field, direction, tie-breaker |
| Page 0 / page 1 | No missing/duplicate rows on static data |
| Count query | Exact **root** count, not multiplied by JOINs |
| To-many filter | EXISTS/JOIN creates no unwanted duplicates |
| Input containing `%`, `_`, quotes | Proper LIKE semantics and no injection |
| Null field | WHERE/IS NULL matches business rules |
| Other-tenant data | Absent from both content **and count** |
| Native result mapping | Accurate numeric, enum, and timestamp types |

### 27.1. Do Not Assert Row Count Alone

A test asserting "query returns 5 rows" can pass with the wrong 5 rows. Verify IDs, ordering, field values, aggregates, and access permissions.

### 27.2. Test SQL Shape When Performance Matters

Use Hibernate SQL logging/`StatementInspector` or Statistics in isolated tests to confirm:

- No N+1.
- No unintended multiple to-many fetch joins.
- Pagination is pushed down to SQL when required.
- No unexpected JOINs.
- Statement count per use case stays within reasonable bounds.

Never snapshot exact SQL aliases or whitespace as permanent contracts, because Hibernate versions/dialects can change implementation details while preserving semantics.

### 27.3. Test Against a Real Database

H2 or in-memory databases enable fast tests yet do not guarantee identical query plans, collations, timezones, indexes, SQL syntax, or lock semantics as production.

If native queries or HQL extensions target PostgreSQL/SQL Server/Oracle, run integration tests against the matching database product/version, such as via Testcontainers where appropriate.

## 28. Refactoring and the Static Metamodel

One reason teams pick Criteria is IDE/compiler refactoring support.

### 28.1. HQL Uses String Property Paths

~~~hql
select o from PurchaseOrder o
where o.totalAmount >= :minimum
~~~

If `totalAmount` is renamed in Java, the compiler still compiles the query string, and the error surfaces only during runtime query parsing or integration tests.

### 28.2. Criteria with the Metamodel

~~~java
Path<BigDecimal> total =
    root.get(PurchaseOrder_.totalAmount);
~~~

When the metamodel regenerates properly, renaming a Java property updates the generated symbol and triggers compile errors wherever the old symbol is used.

### 28.3. String-Based Criteria Shares HQL's Weakness

~~~java
root.get("totalAmount")
~~~

Thus you cannot say Criteria automatically catches every property-name error at compile time. To gain type safety, configure the annotation processor and use the metamodel consistently.

### 28.4. HQL Is Not Always Harder to Refactor If Queries Are Few

A repository with five short HQL queries, thorough integration tests, and clear code reviews can cost less to maintain than a complex Criteria abstraction layer. Compile-time validation matters, but it is not the sole factor.

## 29. Query Plans, Caching, and Dynamic Query Shapes

Dynamic queries via HQL strings or Criteria can produce many **query shapes**—different combinations of WHERE/JOIN/ORDER BY.

With 12 independent filters, theoretically there are up to:

\[
2^{12} = 4096
\]

on/off filter combinations. Not every combination occurs in practice, and the database/ORM does not necessarily cache one plan per combination. Still, this shows that dynamic builders can generate many distinct SQL shapes.

### 29.1. Query Shape vs. Bind Values

The same query:

~~~hql
where o.status = :status
~~~

with `PAID` or `COMPLETED` shares the exact same SQL structure and differs only in bind values, benefiting from prepared-statement/query-plan caching depending on the database.

When JOIN/WHERE/ORDER clauses change per combination, SQL shapes vary and increase parse/plan overhead—while also allowing each shape to include only needed predicates so the optimizer can choose tailored plans.

Never claim "one SQL shape for all filters is always fastest" or "dynamic shapes are always better". Measure your workload.

### 29.2. Balancing Flexibility and Supported Combinations

A UI might only need 4 well-defined product search modes. Rather than giving clients 30 arbitrary operators and an open-ended DSL, constrain use cases to curb query shapes, complexity, and risk.

### 29.3. Batching/Filtering with IN

If a filter receives thousands of IDs, `IN (:ids)` can hit bind-parameter limits and dialect constraints. Batch or adopt another strategy for large lists; Criteria, HQL, and native SQL all face this issue.

## 30. Real-World Decision Scenarios

### Scenario A — CRUD Service Filtering by ID and Status

**Preference:** HQL/JPQL or Spring Data repository query. Criteria adds unnecessary verbosity.

~~~hql
select o from PurchaseOrder o
where o.id = :id and o.status = :status
~~~

### Scenario B — Admin Search with 10 Optional Filters

**Preference:** Criteria/Specifications, especially when filters compose and get reused. Controlled HQL string building also works if branch counts stay manageable.

### Scenario C — Monthly Revenue Report

**Preference:** HQL projection if grouping/aggregation is simple, or native SQL if DB-specific date bucketing/window functions are needed. Never load millions of entities to group in Java when the DB can aggregate accurately.

### Scenario D — Fetching Order Details with Customer

**Preference:** HQL `join fetch` for to-one, or Criteria fetch/EntityGraph as appropriate. Pick the fetch plan based on required data, not API preference.

### Scenario E — Finding Orders with at Least One Line Matching Dynamic Conditions

**Preference:** HQL EXISTS if the query is static; Criteria Subquery when multiple optional EXISTS clauses are added or omitted by filters.

### Scenario F — JSONB Containment on PostgreSQL

**Preference:** native SQL or intentional Hibernate functions/custom mappings. Test indexes, SQL semantics, and DB compatibility.

### Scenario G — Moving Many Rows from DRAFT to CANCELLED

**Preference:** HQL/Criteria bulk DML if simple, native SQL if DB-specific logic is required. Mind versions, callbacks, tenancy, and persistence context state.

### Scenario H — A Product Supporting Both PostgreSQL and Oracle

**Preference:** standard JPQL/Criteria for regular business queries; isolate native/vendor-specific reports behind adapters tested on each DB. Mark and test HQL extensions for cross-DB compatibility.

## 31. Final Decision Matrix

| Requirement | Usually Best Fit | Why |
| --- | --- | --- |
| Fixed, short, entity-centric query | HQL/JPQL | Readable and easy to maintain |
| A few optional conditions | Controlled HQL fragments or Criteria | Both work well; pick by team preference |
| Many composable, reusable conditions | Criteria/Specification | Predicate composition and type-aware API |
| Multiple dynamic OR/EXISTS clauses | Criteria or tailored query builder | Clear condition tree |
| Simple aggregates | HQL projection | Concise, expressed at entity level |
| Reports with complex windows/CTEs | Advanced HQL or native SQL | Compare clarity and generated SQL |
| Database-specific tuning | Native SQL | Direct control of DB syntax/features |
| Managed entities needed for updates | HQL/Criteria entity query | Natural ORM lifecycle |
| Read-only DTO API | Any of the three | Prioritize minimal columns and clear mapping |
| Dynamic sort switching | Criteria or whitelisted HQL/SQL | Never concatenate raw client strings |
| Portability across JPA providers | Standard JPQL or standard JPA Criteria | Minimize vendor extensions |
| Single target database | Native SQL is viable | If it makes the query clearer/faster and is tested |
| To-many pagination | Two-step, batch/projection | Query language alone does not solve it |
| N+1 issues | Change fetch plan | Not solved merely by switching HQL to Criteria |
| Large bulk updates | Bulk HQL/Criteria/native | Decide by logic and transaction semantics |

**Practical recommendation:** default to HQL for stable queries; choose Criteria when **dynamism brings real compositional benefits**; choose native SQL when **direct SQL control/expressiveness is needed** and you accept dialect-specific testing obligations. Every choice still requires inspecting SQL and protecting business invariants.

## 32. Pre-Merge Checklist for a New Query

- [ ] Business requirements and expected output are clearly documented.
- [ ] Entity result vs. DTO projection is chosen intentionally.
- [ ] HQL/Criteria/native choice matches dynamism and complexity.
- [ ] User data is never concatenated directly into HQL/SQL.
- [ ] ORDER BY uses only whitelisted identifiers/fields.
- [ ] Tenant/authorization filters cannot be bypassed.
- [ ] Null, empty list, LIKE, and timezone semantics are explicit.
- [ ] AND/OR filters and EXISTS subqueries are tested.
- [ ] Pagination has deterministic sorting and accurate counts.
- [ ] Collection fetch joins are avoided on directly paginated queries.
- [ ] No unintended N+1 queries or Cartesian products.
- [ ] Bulk queries do not accidentally bypass version/lifecycle rules.
- [ ] Generated SQL and execution plan were reviewed on the target DB.
- [ ] Native/HQL extensions are documented as intentional dependencies.
- [ ] Integration tests cover filter combinations and edge cases.
- [ ] Appropriate metrics or query bounds exist for production load.

## 33. Practice Exercises

### Exercise 1 — Choosing the Tool

A service only needs to find an Order by ID and status. Should you use HQL or Criteria? Explain the boilerplate cost and maintainability trade-offs.

### Exercise 2 — Dynamic Filters

A screen filters by status, customerId, minimumTotal, and a time range. Write a Criteria query that adds predicates only when the user provides the corresponding filter.

### Exercise 3 — Safe HQL String Builder

A developer wrote:

~~~java
hql.append(" and c.name = '" + input + "'");
~~~

Identify the risk and fix it using a named parameter. How should dynamic ORDER BY be handled?

### Exercise 4 — Static Metamodel

Compare:

~~~java
root.get("totalAmount")
~~~

with:

~~~java
root.get(PurchaseOrder_.totalAmount)
~~~

Which one helps the compiler detect field-rename refactors when the annotation processor runs properly?

### Exercise 5 — Count and To-Many JOIN

An Order has 5 OrderLines. A count query JOINs lines and runs `count(order)`. Why can the total Order count be wrong? Propose `countDistinct` or `EXISTS`.

### Exercise 6 — Reusable Criteria Predicates

Why should you not take a `Predicate` created with the list query's `Root` and attach it straight to the count query? What should you reuse instead?

### Exercise 7 — Window Functions

A report needs the top 3 Orders by total amount for each Customer. Compare native SQL with `ROW_NUMBER() OVER(PARTITION BY ...)` against advanced HQL. When does standard Criteria become hard to read?

### Exercise 8 — SQL Performance

Two implementations—HQL and Criteria—generate identical SQL, yet a reviewer claims Criteria is faster. What would you inspect to verify? Why is changing the Java API alone insufficient?

### Exercise 9 — LIKE and Wildcards

A user searches for a name containing `100%`. Why is parameter binding alone insufficient to treat `%` as literal? Propose an escape strategy and test on a real DB.

### Exercise 10 — Empty IN

An API receives a list of customer IDs a user is allowed to view. If the list is empty, what goes wrong if the query builder skips the `IN :ids` filter? What is the safe fix?

### Exercise 11 — Pagination

A Criteria query fetch-joins `Order.lines` and calls `setMaxResults(20)`. Why can in-memory pagination happen? Describe two-step pagination.

### Exercise 12 — Multi-DB Portability

An application claims PostgreSQL and SQL Server support, yet a query uses a PostgreSQL-only function. How would you change code/tests or clarify the support scope?

### Exercise 13 — Bulk DML

A bulk HQL UPDATE updates status on many Orders that have `@Version`. What can happen if version bumping and persistence context refreshing are not designed?

### Exercise 14 — Architectural Decision

A team already has 40 short HQL queries and wants to rewrite all of them to Criteria "because it's type-safe". Build a table evaluating benefits, costs, and prerequisites before deciding on a migration.

### Exercise 15 — Designing a Query Contract

For a multi-filter Order search, write a test matrix covering no filters, individual filters, AND/OR combinations, time boundaries, nulls, tenant isolation, pagination, sorting, and statement counts.

### Answer Hints

- **Exercise 1:** HQL/JPQL is usually shortest and clearest when queries are stable.
- **Exercise 2:** Build `List<Predicate>`, add when filter != null, pass to `cb.and(...)`.
- **Exercise 3:** Never concatenate raw input; bind `:name`. Sort via enum/whitelist.
- **Exercise 4:** Static metamodel brings property types to Java compile time when generated.
- **Exercise 5:** JOIN multiplies rows by line count; `countDistinct` or `EXISTS` preserves root cardinality.
- **Exercise 6:** Predicates are bound to the old Root/query tree; reuse a builder function to create fresh Predicates for the count root.
- **Exercise 7:** SQL windows are concise and clear when supported by the DB; advanced HQL works well when dialect translation is clean.
- **Exercise 8:** Compare SQL, binds, indexes, execution plans, row counts, caching, and workload.
- **Exercise 9:** `%` remains a LIKE wildcard; escape specially and specify the escape character.
- **Exercise 10:** Skipping the filter can expose all Orders; return an empty result or false predicate.
- **Exercise 11:** JOIN rows can split collections, forcing Hibernate to paginate in memory; page IDs first.
- **Exercise 12:** Isolate dialect-specific functions or rewrite as a portable query, and test on both DBs.
- **Exercise 13:** Bulk DML can bypass ORM versioning/callbacks and leave managed entities stale.
- **Exercise 14:** Migration is only worthwhile when composition/metamodel/refactoring gains outweigh rewrite cost and risk.
- **Exercise 15:** Assert exact ID sets, ordering, and authorization, not just row counts.

---

## Conclusion

**HQL, Criteria, and SQL are three ways to express queries with different trade-offs—not three tiers of quality from worst to best.** HQL excels in readability for stable queries; Criteria excels in dynamic conditions and composition; native SQL excels when direct control over SQL features and plans is required.

Across all three, what matters most remains **accurate business semantics, safely bound parameters, proper pagination and relationship handling, unbypassable access control, and SQL measured/tested against the real database**. Choose whichever tool helps the team satisfy those requirements with the lowest overall complexity—not slogans like "Criteria is always better than HQL" or "native SQL is always faster than Hibernate".
