# Reusing Conditions Without Breaking Aliases or Query Scope in the Hibernate Criteria API

In Hibernate/Jakarta Persistence applications, different queries often share **the exact same business filtering rules**: finding active orders, restricting data to the current tenant, filtering by date range or status, and counting matching records for pagination. A natural desire is writing those conditions once and reusing them across multiple queries.

The mistake hides in the word **"reuse"**. A Criteria API `Predicate`, `Path`, `Root`, or `Join` object is not a standalone SQL fragment you can drop into any query. It is a **node inside a query tree** bound to the data source, logical alias, association joins, and *scope* of the query that created it.

If you take a predicate built from `dataRoot` and attach it to a `countQuery` that has a different `countRoot`, Hibernate may fail to locate the corresponding SQL table group, emit invalid aliases, raise semantic model errors, or generate unexpected SQL. Even if a particular Hibernate version happens to accept one specific case, this design is neither portable nor reliable reuse.

Core principle of this lesson:

> **Reuse the rules or functions that build conditions; create fresh Criteria nodes bound to the exact `Root`, `Join`, `CriteriaQuery`, and query scope they serve.**

This document explains the nature of aliases and scope in Criteria, demonstrates how to write safely reusable filters, manages joins per query, constructs data/count queries, handles correlated subqueries, covers Spring Data `Specification`, multi-tenant scoping, testing, and common pitfalls.

## 1. Problem Statement: One Filter, Multiple Query Types

Suppose an order administration page needs to:

- Fetch a list of orders by status, time range, and total amount.
- Count total matching orders for pagination metadata.
- Sum total revenue for the same set of orders.
- Fetch IDs of orders eligible for a bulk operation.
- Check whether any late-delivery orders exist.

These queries have different `SELECT` and `FROM` clauses, yet share the same logical predicates:

```text
tenantId = currentTenant
AND status IN (PAID, SHIPPED)
AND createdAt >= fromInclusive
AND createdAt < toExclusive
AND totalAmount >= minTotal
```

Copy-pasting filters in five places makes it easy to forget a security predicate or let the data page and count drift out of sync. Sharing a pre-built `Predicate` instance runs afoul of Criteria tree scoping.

The solution is keeping **immutable filter values** and a **factory/helper that builds fresh expressions for each root**.

### 1.1. Proper Boundary Diagram

```mermaid
flowchart TD
    F["OrderFilter: normalized input values"] --> B["OrderPredicateFactory / reusable filter logic"]
    B --> D["CriteriaQuery<Order>: separate dataRoot"]
    B --> C["CriteriaQuery<Long>: separate countRoot"]
    B --> A["CriteriaQuery<Revenue>: separate aggregateRoot"]
    D --> DP["Predicate/Path/Join for data query"]
    C --> CP["Predicate/Path/Join for count query"]
    A --> AP["Predicate/Path/Join for aggregate query"]
```

The predicate-building function is reusable. The nodes produced during each call belong to **their respective query tree**.

## 2. Running Data Model

Examples use a multi-tenant sales domain:

```java
public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private java.util.List<OrderLine> lines = new java.util.ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
}
```

```java
@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private Long tenantId;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false)
    private boolean active;

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public boolean isActive() { return active; }
}
```

```java
@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
}
```

Database tables may have columns `purchase_order.tenant_id`, `purchase_order.customer_id`, and `order_line.order_id`. Criteria uses Java attribute names such as `root.get("createdAt")`, **not** the column name `created_at`.

## 3. A Criteria Tree Is Not a Standalone SQL String

Core types of the Jakarta Persistence Criteria API:

| Type | Function | Scope to Understand |
|---|---|---|
| `CriteriaBuilder` | Creates queries, predicates, expressions, operations | Factory; not a query data source itself |
| `CriteriaQuery<T>` | Represents a SELECT query returning type `T` | Its own query tree |
| `Root<X>` | Root entity declared in `FROM` | Belongs to one query/from clause |
| `Path<X>` | Attribute path originating from a root/join | Bound to parent path |
| `Join<Z, X>` | Association join node | Bound to parent from/join |
| `Predicate` | Boolean expression | Usually references Paths/Joins belonging to a query |
| `Subquery<T>` | Nested query inside a parent query | Has internal scope and parent correlation |
| `ParameterExpression<T>` | Typed parameter placeholder | Must be bound on the executed query |
| `Selection<T>` | SELECT item / result alias | Selection-specific scope |
| `Order` | Sort expression | Derived from an expression in the query |

Formally:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root = query.from(PurchaseOrder.class);

Predicate p =
    cb.equal(root.get("status"), OrderStatus.PAID);

query.select(root).where(p);
```

`p` does not hold SQL text that can be copied to any query. It holds a reference to `root.get("status")`, where `root` belongs to the current `query`.

### 3.1. HQL/Criteria-Level Aliases and SQL Aliases Are Not Identical

A JPQL/HQL query uses:

```hql
select o
from PurchaseOrder o
where o.status = :status
```

Here `o` is an HQL identification variable. Hibernate may emit SQL with aliases like `po1_0` or any generated alias:

```sql
SELECT po1_0.id, po1_0.status, ...
FROM purchase_order po1_0
WHERE po1_0.status = ?;
```

The SQL alias is an internal detail of the SQL translator and Dialect; it is not a string you should invent and attach to arbitrary Criteria nodes.

### 3.2. `root.alias(...)` Does Not Fix Scope Errors

Criteria allows assigning an alias:

```java
Root<PurchaseOrder> root = query.from(PurchaseOrder.class);
root.alias("orderRoot");
```

This alias can help with selections/tuples or modeling queries, yet it **does not turn a root into a global node**. Giving two roots in two queries the same alias string does not make a `Predicate` from the first query valid in the second.

The issue lies in **root object identity and AST scope**, not the alias name visible in source code.

## 4. Anti-Pattern: Storing a Pre-Built `Predicate` for Multiple Queries

The following code is broken:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);

Predicate paid =
    cb.equal(dataRoot.get("status"), OrderStatus.PAID);

dataQuery.select(dataRoot).where(paid);

// Different query, different root.
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot))
          .where(paid); // BAD DESIGN: paid points to dataRoot.
```

`paid` was created from `dataRoot`, whereas `countQuery` only declares `countRoot`. When translating to SQL, the translator may fail to locate the table group for `dataRoot` inside `countQuery` or generate invalid SQL.

Common errors seen across versions and scenarios:

- `Could not locate TableGroup` or missing table group messages.
- `Invalid path` / alias resolution errors.
- `Already registered a copy` in certain Semantic Query Model copy flows.
- Missing SQL alias in `FROM` errors.
- Incorrect counts if nodes/joins are reused improperly.

Exact exception names are implementation details, **not a standard to validate designs against**. Even if one test passes by coincidence, never rely on sharing nodes across independent queries.

### 4.1. "Same Entity Type" Does Not Mean "Same Root"

`dataRoot` and `countRoot` both have type `PurchaseOrder`, yet they were created by separate queries. Just as two Java variables of the same class do not automatically refer to the same object, two `Root<PurchaseOrder>` instances are not interchangeable across query trees.

## 5. Right Way: Reuse Predicate-Building Functions

Instead of storing a `Predicate`, store **the recipe that builds the Predicate**:

```java
static Predicate hasStatus(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        OrderStatus status) {

    return cb.equal(root.get("status"), status);
}
```

Use in the data query:

```java
CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);

dataQuery.select(dataRoot)
         .where(hasStatus(
             cb, dataRoot, OrderStatus.PAID
         ));
```

Use in the count query:

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot))
          .where(hasStatus(
              cb, countRoot, OrderStatus.PAID
          ));
```

Each call builds a fresh `Predicate` pointing to the proper root. Reuse happens in the `hasStatus` function and the `PAID` value, not in the constructed nodes.

### 5.1. What Dependencies Should a Helper Signature Accept?

A clean helper should accept:

- `CriteriaBuilder` to build expressions.
- `Root<T>` or properly scoped `From<?, T>`/`Join<?, T>`.
- Filter values, ideally in an immutable object.
- If a subquery is needed: `CriteriaQuery<?>` or an appropriate `CommonAbstractCriteria`/`Subquery<?>`.
- If joins are needed: a query-local join registry rather than a global cache.

Never have a predicate helper create a new `EntityManager` or start transactions when it only needs to build predicates. Doing so blurs query boundaries and makes testing harder.

## 6. Creating Immutable Filter Objects

Suppose a request carries these criteria:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Set;

public record OrderFilter(
    Set<OrderStatus> statuses,
    BigDecimal minTotal,
    BigDecimal maxTotal,
    Instant fromInclusive,
    Instant toExclusive,
    String customerName
) {
    public OrderFilter {
        statuses = statuses == null
            ? null
            : Set.copyOf(statuses);
    }
}
```

`OrderFilter` holds **values** and holds no `Root`, `Path`, or `Predicate`. It can be passed to:

- Data queries.
- Count queries.
- Aggregate queries.
- Existence queries.
- ID-fetching queries.

If `customerName` needs normalization, do it in validation/normalization or consistently inside the helper. Never lowercase in the data query while comparing case-sensitively in the count query.

### 6.1. Define the Meaning of Empty Status Sets Explicitly

Three distinct cases:

1. `statuses == null`: do not apply a status filter.
2. `statuses.isEmpty()`: no status is permitted; empty result.
3. Non-empty: filter by the given set.

If business rules choose another meaning for empty lists, document it clearly. Never let one query ignore an empty list while another emits DBMS-incompatible `IN ()`.

## 7. Reusable Root-Attribute Filter Builder

A helper constructing all root-level conditions:

```java
import jakarta.persistence.criteria.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class OrderFilters {

    private OrderFilters() {}

    public static List<Predicate> rootPredicates(
            CriteriaBuilder cb,
            Root<PurchaseOrder> root,
            OrderFilter filter,
            Long currentTenantId) {

        List<Predicate> conditions = new ArrayList<>();

        // Mandatory condition, independent of request.
        conditions.add(cb.equal(
            root.get("tenantId"),
            currentTenantId
        ));

        if (filter.statuses() != null) {
            if (filter.statuses().isEmpty()) {
                conditions.add(cb.disjunction());
            } else {
                conditions.add(
                    root.get("status").in(filter.statuses())
                );
            }
        }

        if (filter.minTotal() != null) {
            conditions.add(cb.greaterThanOrEqualTo(
                root.<BigDecimal>get("totalAmount"),
                filter.minTotal()
            ));
        }

        if (filter.maxTotal() != null) {
            conditions.add(cb.lessThanOrEqualTo(
                root.<BigDecimal>get("totalAmount"),
                filter.maxTotal()
            ));
        }

        if (filter.fromInclusive() != null) {
            conditions.add(cb.greaterThanOrEqualTo(
                root.<Instant>get("createdAt"),
                filter.fromInclusive()
            ));
        }

        if (filter.toExclusive() != null) {
            conditions.add(cb.lessThan(
                root.<Instant>get("createdAt"),
                filter.toExclusive()
            ));
        }

        return conditions;
    }
}
```

Key details:

- Every call to `rootPredicates` creates a **new List and new Predicates**.
- Paths are created from the `root` passed to that invocation.
- `currentTenantId` is a trusted server-determined value.
- `cb.disjunction()` expresses "match no rows" for an empty status set.
- `maxTotal` and `minTotal` do not validate range ordering by themselves; validate separately.

### 7.1. Applying the Condition List

```java
List<Predicate> predicates =
    OrderFilters.rootPredicates(
        cb, root, filter, currentTenantId
    );

query.where(predicates.toArray(Predicate[]::new));
```

If combining with another predicate:

```java
predicates.add(cb.isNotNull(root.get("createdAt")));

query.where(cb.and(predicates.toArray(Predicate[]::new)));
```

Do not call `where(...)` multiple times expecting it to append with `AND`. A new `where` call **replaces** previously set restrictions. Accumulate conditions into a single final logical tree.

## 8. Data Query and Count Query Must Have Separate Roots

Example paginated search method:

```java
public List<PurchaseOrder> findPage(
        EntityManager em,
        OrderFilter filter,
        Long tenantId,
        int offset,
        int limit) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<PurchaseOrder> query =
        cb.createQuery(PurchaseOrder.class);

    Root<PurchaseOrder> root =
        query.from(PurchaseOrder.class);

    List<Predicate> predicates =
        OrderFilters.rootPredicates(
            cb, root, filter, tenantId
        );

    query.select(root)
         .where(predicates.toArray(Predicate[]::new))
         .orderBy(
             cb.desc(root.get("createdAt")),
             cb.desc(root.get("id"))
         );

    return em.createQuery(query)
             .setFirstResult(offset)
             .setMaxResults(limit)
             .getResultList();
}
```

Count query:

```java
public long countOrders(
        EntityManager em,
        OrderFilter filter,
        Long tenantId) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<Long> query =
        cb.createQuery(Long.class);

    Root<PurchaseOrder> root =
        query.from(PurchaseOrder.class);

    List<Predicate> predicates =
        OrderFilters.rootPredicates(
            cb, root, filter, tenantId
        );

    query.select(cb.count(root))
         .where(predicates.toArray(Predicate[]::new));

    return em.createQuery(query).getSingleResult();
}
```

Both queries invoke **the same helper** yet create separate roots. Filter logic stays consistent without mixing scopes.

### 8.1. Different Responsibilities of Data vs. Count

| Part | Data Query | Count Query |
|---|---|---|
| Root | Separate | Separate |
| Filter logic | Shared helper | Shared helper |
| Selection | Entity or DTO | `count`/`countDistinct` |
| Ordering | Yes, if API requires | Usually unnecessary |
| Pagination | `setFirstResult`/`setMaxResults` | No |
| Association fetching | Per use case | Usually no fetching |
| Grouping | Only when needed | Needs redesign if counting groups |

Never try to "copy the whole data query and swap select for count" when the query has fetch joins, grouping/having, or specialized projections.

## 9. Why SQL Aliases Cannot Be Reused by Assigning Matching Names

A developer might try:

```java
Root<PurchaseOrder> dataRoot = dataQuery.from(PurchaseOrder.class);
dataRoot.alias("o");

Root<PurchaseOrder> countRoot = countQuery.from(PurchaseOrder.class);
countRoot.alias("o");
```

and assume `cb.equal(dataRoot.get("status"), ...)` works in `countQuery` because both roots share the alias `"o"`.

Wrong. The alias name is **node metadata**, not a "rebind to new root" mechanism. The predicate still references the `dataRoot` object.

Distinguish clearly:

- **Logical alias in Criteria/HQL**: symbolic name within one query scope.
- **SQL table alias**: alias Hibernate generates in final SQL.
- **Root identity**: the specific node appearing in a query's `FROM`.
- **Scope**: where a root/path may validly be referenced.

Reusing an alias string does not move a `Path` from one scope to another.

### 9.1. Tuple/Selection Aliases Are a Different Case

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<PurchaseOrder> root = cq.from(PurchaseOrder.class);

cq.multiselect(
    root.get("id").alias("orderId"),
    root.get("status").alias("orderStatus")
);
```

Names `"orderId"`/`"orderStatus"` are used to read `Tuple` elements:

```java
Tuple row = em.createQuery(cq).getResultList().get(0);
Long id = row.get("orderId", Long.class);
```

They **do not** make those `Path`s attachable to other queries. Selection aliases may also be subject to uniqueness rules in compound selections; avoid duplicate aliases.

## 10. Joins Are Also Query-Scoped Nodes

Filtering by customer name requires a join:

```java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.INNER);

Predicate p = cb.like(
    cb.lower(customer.get("fullName")),
    "%an%"
);
```

`customer` was created from that specific `root`. Never pass that join into a count query with a different root.

Anti-pattern:

```java
Join<PurchaseOrder, Customer> dataCustomer =
    dataRoot.join("customer");

Predicate customerNameFilter = cb.like(
    dataCustomer.get("fullName"),
    "An%"
);

// countRoot is a different Root:
countQuery.where(customerNameFilter); // Wrong scope.
```

Right approach: each query creates its own join and builds predicates from that join.

### 10.1. Join Type Affects Semantics

`INNER JOIN` keeps only roots with a matching association. `LEFT JOIN` keeps roots without an association, yet placing a condition on right-side columns in `WHERE` can still exclude NULL roots.

For an optional customer:

```java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.LEFT);

Predicate exactName =
    cb.equal(customer.get("fullName"), "An");

query.where(exactName);
```

A `WHERE` condition can cause `LEFT JOIN` to behave like an inner filter for this purpose.

If you want to filter **right-side rows while keeping unmatched roots**, consider placing predicates in `join.on(...)` with suitable selection/aggregation. Never mechanically move predicates back and forth between `ON` and `WHERE`.

## 11. Safely Reusing Helpers That Create Joins

A straightforward helper:

```java
static Predicate customerNameContains(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        String name) {

    Join<PurchaseOrder, Customer> customer =
        root.join("customer", JoinType.INNER);

    String pattern = "%" +
        name.toLowerCase(java.util.Locale.ROOT)
        + "%";

    return cb.like(
        cb.lower(customer.get("fullName")),
        pattern
    );
}
```

This helper creates a fresh join on the passed root, avoiding cross-query scope errors. Yet another issue remains: calling multiple helpers on the same association can create **duplicate joins**.

Example:

```java
Predicate p1 = customerNameContains(cb, root, "an");
Predicate p2 = customerIsActive(cb, root); // If this also calls join("customer").
```

The query may end up with two joins to `customer`. For to-one, SQL merely gets an extra join; for to-many, duplicate joins can severely multiply rows or change semantics.

The solution is **sharing joins within the same query**, while **never sharing joins across different queries**.

## 12. Query-Local Join Registry

A simple approach for a commonly used association is creating an object holding joins for one specific root:

```java
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Root;

public final class OrderJoins {

    private final Root<PurchaseOrder> root;

    private Join<PurchaseOrder, Customer> customer;

    public OrderJoins(Root<PurchaseOrder> root) {
        this.root = root;
    }

    public Join<PurchaseOrder, Customer> customerInner() {
        if (customer == null) {
            customer = root.join("customer", JoinType.INNER);
        }
        return customer;
    }
}
```

In the data query:

```java
Root<PurchaseOrder> root = query.from(PurchaseOrder.class);
OrderJoins joins = new OrderJoins(root);

Join<PurchaseOrder, Customer> customer = joins.customerInner();

Predicate p1 = cb.like(
    cb.lower(customer.get("fullName")),
    "%an%"
);

Predicate p2 = cb.isTrue(customer.get("active"));

query.where(cb.and(p1, p2));
```

In the count query, create a **fresh** registry:

```java
Root<PurchaseOrder> root = countQuery.from(PurchaseOrder.class);
OrderJoins joins = new OrderJoins(root);
// Count helpers use this new joins instance.
```

### 12.1. Never Cache Joins in a Singleton

Wrong design:

```java
@Service
public class GlobalJoinCache {
    private Join<PurchaseOrder, Customer> customerJoin;
}
```

A `Join` depends on its root and query, not singleton state. If the service handles multiple requests/transactions, storing joins causes scope bugs, race conditions, and leaked query trees.

A proper join registry has a **short lifecycle matching one query builder context** and is never shared across independent queries.

### 12.2. Join Cache Keys Must Capture Join Type and `ON` Semantics

If using a map across many associations, the key cannot simply be `"customer"`. The same association might be joined as `LEFT` or `INNER`, or carry different `ON` predicates. Reusing the wrong join type/ON alters query results.

In the `OrderJoins` example above, only `INNER` is explicitly supported. If both LEFT and INNER are needed, provide distinct methods/cache keys or restructure the query.

## 13. Filter Builders Accepting a Query-Local Context

A pattern that keeps code clean when multiple predicates share joins is a local context:

```java
public final class OrderQueryContext {

    private final CriteriaBuilder cb;
    private final Root<PurchaseOrder> root;
    private final OrderJoins joins;

    public OrderQueryContext(
            CriteriaBuilder cb,
            Root<PurchaseOrder> root) {

        this.cb = cb;
        this.root = root;
        this.joins = new OrderJoins(root);
    }

    public Predicate status(OrderStatus status) {
        return cb.equal(root.get("status"), status);
    }

    public Predicate customerActive() {
        return cb.isTrue(joins.customerInner().get("active"));
    }

    public Predicate customerName(String pattern) {
        return cb.like(
            cb.lower(joins.customerInner().get("fullName")),
            pattern
        );
    }
}
```

Both the data query and count query instantiate a fresh `OrderQueryContext` around their own root. Helpers reuse how conditions are expressed while confining nodes to the proper scope.

**`QueryContext` here is an application-created helper**, not the Hibernate persistence context. Avoid overly generic naming that blurs those two concepts.

## 14. Separating Pure Logic from the Criteria Tree

Not every part of filtering needs `CriteriaBuilder`. Several steps belong in pure Java:

- Case normalization per policy.
- Range validation `min <= max`.
- Converting local dates to consistent instants/timezones.
- Parsing status text into valid enums.
- Applying defaults and capping page size.
- Whitelisting sort fields.
- Escaping wildcards for `LIKE`.
- Enforcing maximum sizes on `IN` sets.

Example:

```java
public static String likeContainsPattern(String input) {
    String normalized =
        input.strip().toLowerCase(java.util.Locale.ROOT);

    String escaped = normalized
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");

    return "%" + escaped + "%";
}
```

In Criteria:

```java
Predicate nameFilter = cb.like(
    cb.lower(customerJoin.get("fullName")),
    likeContainsPattern(filter.customerName()),
    '!'
);
```

`likeContainsPattern` can be reused across any number of queries without alias risk because it only processes Java values and holds no `Path`.

### 14.1. Do Not Confuse Normalization with Authorization

An optional filter can be omitted. However, `tenantId = currentTenant` or `deleted = false` (if the domain uses soft deletes) must always be enforced per server policy. Never let the client decide whether guards are added.

## 15. Combining Conditions with `AND` and `OR` Without Losing Scope

Suppose filtering:

```text
tenant = T
AND
(status = PAID OR status = SHIPPED)
AND
(total >= minTotal)
```

Right approach:

```java
Predicate allowedStatuses = cb.or(
    cb.equal(root.get("status"), OrderStatus.PAID),
    cb.equal(root.get("status"), OrderStatus.SHIPPED)
);

Predicate tenant = cb.equal(
    root.get("tenantId"), currentTenantId
);

Predicate minTotal = cb.greaterThanOrEqualTo(
    root.<BigDecimal>get("totalAmount"),
    minAmount
);

query.where(cb.and(
    tenant,
    allowedStatuses,
    minTotal
));
```

Using `cb.or(tenant, allowedStatuses, minTotal)` produces completely different logic and can leak across tenants. That is a business/security bug, not just a syntax error.

### 15.1. `conjunction` and `disjunction`

- `cb.conjunction()`: predicate true with zero conjuncts.
- `cb.disjunction()`: predicate false with zero disjuncts.

Use them when logic explicitly calls for them:

```java
Predicate noneAllowed = cb.disjunction();

Predicate noExtraRestriction = cb.conjunction();
```

Do not abuse `conjunction()` inside a mandatory filter helper; it can accidentally turn missing access-control data into an always-true condition.

### 15.2. Each `where(...)` Call Sets the Query's Restrictions

Wrong expectation:

```java
query.where(tenantPredicate);
query.where(statusPredicate); // Can replace tenantPredicate.
```

Right way:

```java
query.where(cb.and(
    tenantPredicate,
    statusPredicate
));
```

Or collect all predicates into a list and call `where` once after finishing all filters.

## 16. Count Queries and Duplicate Roots with To-Many Joins

A query finding customers with PAID orders:

```java
CriteriaQuery<Customer> dataQuery =
    cb.createQuery(Customer.class);

Root<Customer> customer = dataQuery.from(Customer.class);
Join<Customer, PurchaseOrder> orders =
    customer.join("orders", JoinType.INNER);

dataQuery.select(customer)
         .distinct(true)
         .where(cb.equal(
             orders.get("status"), OrderStatus.PAID
         ));
```

If a customer has 5 PAID orders, the SQL join can generate 5 rows for that customer.

The matching count query **cannot** simply do:

```java
countQuery.select(cb.count(countRoot));
```

on the same join and expect the customer count. It can count 5 joined rows.

When count needs unique customers:

```java
countQuery.select(
    cb.countDistinct(countRoot.get("id"))
);
```

Still, the join condition must be **rebuilt against `countRoot`**, never reusing `orders` from the data query.

### 16.1. `countDistinct` Also Has a Cost

`countDistinct(id)` may require sorting/hashing or deduplication work. If you only need to know whether each customer has at least one PAID order, `EXISTS` is often clearer and avoids join multiplication at the query-logic level.

Nevertheless, base the choice on SQL execution plans and your target DBMS. `EXISTS` is not a guarantee of always being faster.

## 17. Reusing "Has At Least One Child" Rules with Subqueries

Requirement: fetch customers with at least one PAID order. We want to reuse the same rule in both the customer-fetching query and customer-counting query.

The safe approach is a helper accepting the **outer query** and **outer root**, creating a fresh `Subquery` on each call:

```java
static Predicate hasPaidOrder(
        CriteriaBuilder cb,
        CriteriaQuery<?> outerQuery,
        Root<Customer> customer) {

    Subquery<Long> sq = outerQuery.subquery(Long.class);

    Root<PurchaseOrder> order = sq.from(PurchaseOrder.class);

    sq.select(cb.literal(1L));

    sq.where(
        cb.equal(
            order.get("customer").get("id"),
            customer.get("id")
        ),
        cb.equal(
            order.get("status"),
            OrderStatus.PAID
        )
    );

    return cb.exists(sq);
}
```

Data query:

```java
CriteriaQuery<Customer> data =
    cb.createQuery(Customer.class);

Root<Customer> dataCustomer = data.from(Customer.class);

data.select(dataCustomer)
    .where(hasPaidOrder(cb, data, dataCustomer));
```

Count query:

```java
CriteriaQuery<Long> count =
    cb.createQuery(Long.class);

Root<Customer> countCustomer = count.from(Customer.class);

count.select(cb.count(countCustomer))
     .where(hasPaidOrder(cb, count, countCustomer));
```

Each call creates a subquery attached to **its corresponding outer query**. Inner predicates use the subquery's fresh root and reference the properly scoped outer root.

### 17.1. Never Hold a Global `Subquery`

Wrong:

```java
private Subquery<Long> cachedPaidOrderSubquery;
```

`Subquery` has a parent query and scope. It is not a standalone "query template" to plug into arbitrary outer queries. To reuse it, keep a subquery-building helper like the one above.

## 18. Correlation Scope: Outer Query vs. Subquery

A subquery has an internal scope. There are two common ways to express correlation:

1. Create a separate root in the subquery and compare against a path of the outer root.
2. Call `subquery.correlate(outerRootOrJoin)` to create a correlated root/join via the Criteria API.

Example correlation using `correlate`:

```java
CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

Subquery<Long> sq = cq.subquery(Long.class);

Root<Customer> correlatedCustomer = sq.correlate(customer);

Join<Customer, PurchaseOrder> orders =
    correlatedCustomer.join("orders", JoinType.INNER);

sq.select(cb.literal(1L))
  .where(cb.equal(
      orders.get("status"),
      OrderStatus.PAID
  ));

cq.select(customer)
  .where(cb.exists(sq));
```

`correlatedCustomer` represents the outer query's customer inside the subquery scope. That is different from creating a brand-new unrelated root and hoping Hibernate guesses the relationship.

### 18.1. Correlate Is an Intentional Operation

Use `correlate` when you need to traverse an outer query's association/path inside a subquery. Never use it to "patch" a predicate copied from a data query into a count query. A correlated subquery must still be built for the current **parent query**.

### 18.2. Nested Subqueries Must Distinguish Each Scope

If a query has two levels of subqueries, use clear variable names:

```text
outerCustomerRoot
  -> outerQuery
      -> paidOrderSubquery
          -> subOrderRoot
          -> nestedLineSubquery
              -> subLineRoot
```

Never reuse one generic `root` variable and accidentally reference the wrong level. Especially when entities share an attribute named `id`, scope bugs can be hard to spot because Java types remain valid.

## 19. Correlation and Tenant Filters in Subqueries

In a multi-tenant app, having the right `tenantId` on the outer root may not be enough for every query if the schema allows cross-tenant links or the subquery is reused independently.

Example:

```java
sq.where(
    cb.equal(order.get("customer").get("id"), customer.get("id")),
    cb.equal(order.get("tenantId"), currentTenantId),
    cb.equal(order.get("status"), OrderStatus.PAID)
);
```

If each tenant uses global IDs with strict FKs, some predicates might seem logically implied. Still, do not assume that in security design if schemas, migrations, or non-ORM writers can introduce inconsistent rows.

A sound security policy checks:

- Which entity is the source of tenant identity?
- Can any subquery/join reach another tenant's data?
- Does the user have permission for the requested customer/order?
- Can any code path bypass the filter?
- Do bulk updates/deletes apply tenant conditions?
- Could count queries leak out-of-scope information?

**Right aliases with wrong authorization is still a broken query.** Data scope is just as important as Criteria tree scope.

## 20. `Specification` in Spring Data JPA: Reuse Functions, Do Not Store Nodes

Spring Data JPA provides `Specification<T>` built atop the Criteria API. Each `Specification` describes how to produce a predicate given the `Root`, `CriteriaQuery`, and `CriteriaBuilder` supplied when building a query.

```java
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecifications {

    private OrderSpecifications() {}

    public static Specification<PurchaseOrder> hasStatus(
            OrderStatus status) {

        return (root, query, cb) ->
            status == null
                ? cb.conjunction()
                : cb.equal(root.get("status"), status);
    }

    public static Specification<PurchaseOrder> belongsToTenant(
            Long tenantId) {

        return (root, query, cb) ->
            cb.equal(root.get("tenantId"), tenantId);
    }

    public static Specification<PurchaseOrder> minimumTotal(
            BigDecimal minimum) {

        return (root, query, cb) ->
            minimum == null
                ? cb.conjunction()
                : cb.greaterThanOrEqualTo(
                    root.<BigDecimal>get("totalAmount"),
                    minimum
                );
    }
}
```

Combining them:

```java
Specification<PurchaseOrder> filters =
    OrderSpecifications.belongsToTenant(currentTenantId)
        .and(OrderSpecifications.hasStatus(OrderStatus.PAID))
        .and(OrderSpecifications.minimumTotal(minAmount));
```

This composes **lambdas/helpers**. When Spring Data constructs the data query and count query, it invokes `toPredicate` with each query's separate root and query object, ensuring nodes are built in the proper context.

### 20.1. Never Save the Result of `toPredicate` for Reuse

```java
Predicate cached = specification.toPredicate(
    someRoot, someQuery, cb
);
```

Attaching `cached` to another query causes the exact same scope error as raw Criteria. The reusable object is the `Specification` (the function), not the `Predicate` it produced.

### 20.2. `Specification` Should Not Mutate Query Structure Unnecessarily

A clean Specification primarily describes **filter conditions**. If it runs:

```java
root.fetch("lines", JoinType.LEFT);
query.distinct(true);
query.orderBy(cb.desc(root.get("createdAt")));
```

combining it with other specifications or running it in a count query can alter queries unexpectedly. Depending on Spring Data version, count queries have specific semantics and fetching can throw errors.

Separate fetch plans, ordering, projections, and pagination from filter specifications whenever possible.

### 20.3. Check Your Spring Data JPA Version

Helpers/signatures like `Specification.where(...)` and composition methods can change or be deprecated across Spring Data versions. The core remains `toPredicate(root, query, cb)` called per query context. Follow your project version's API rather than copying old patterns during framework upgrades.

## 21. Join Registries in Specifications: Avoid Shared State

When multiple Specifications need `customer`, there are two approaches:

**Approach A — Create a composite Specification** and manage the join locally inside the lambda:

```java
public static Specification<PurchaseOrder> customerFilters(
        String namePattern,
        boolean activeOnly) {

    return (root, query, cb) -> {
        Join<PurchaseOrder, Customer> customer =
            root.join("customer", JoinType.INNER);

        List<Predicate> filters = new ArrayList<>();

        if (namePattern != null) {
            filters.add(cb.like(
                cb.lower(customer.get("fullName")),
                namePattern,
                '!'
            ));
        }

        if (activeOnly) {
            filters.add(cb.isTrue(customer.get("active")));
        }

        return cb.and(filters.toArray(Predicate[]::new));
    };
}
```

**Approach B — Use a builder/query context** scoped strictly to one query construction and pass local joins between predicates. This works well when queries do not rely on independent Specifications or when a custom repository implementation is used.

Never keep a global `Map<String, Join<?, ?>>`. A shared registry across queries can reuse a Join from the wrong root. If inspecting existing joins via `root.getJoins()`, distinguish association name, join type, and `ON` clauses; design that logic explicitly rather than matching attribute names alone.

## 22. Reusing Filters Without Turning LEFT JOIN into INNER JOIN

Suppose an application fetches **all customers** along with each customer's PAID order count, including customers with zero orders.

Criteria:

```java
CriteriaQuery<Tuple> query = cb.createTupleQuery();
Root<Customer> customer = query.from(Customer.class);

Join<Customer, PurchaseOrder> paidOrders =
    customer.join("orders", JoinType.LEFT);

paidOrders.on(
    cb.equal(paidOrders.get("status"), OrderStatus.PAID)
);

query.multiselect(
    customer.get("id").alias("customerId"),
    cb.count(paidOrders.get("id")).alias("paidCount")
);

query.groupBy(customer.get("id"));
```

Placing `PAID` in `ON` preserves customers without PAID orders at count 0.

If you reuse a helper returning:

```java
cb.equal(paidOrders.get("status"), OrderStatus.PAID)
```

and place it into `query.where(...)`, customers without PAID orders get filtered out. The exact same logical condition `status=PAID` produces different semantics depending on **where in the join it is applied**.

Therefore, when reusing predicates, distinguish whether each one is:

- A `WHERE` filter on the root result.
- An `ON` filter restricting only the joined association.
- A `HAVING` filter after aggregation.
- A predicate inside an `EXISTS` subquery.
- A security guard applied across all queries.

Never design a helper returning a `Predicate` and apply it blindly to any clause without considering semantics.

## 23. Reusing Expressions in GROUP BY and HAVING

A report summing total revenue per customer:

```java
CriteriaQuery<Tuple> query = cb.createTupleQuery();

Root<PurchaseOrder> order = query.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

Expression<BigDecimal> revenue =
    cb.sum(order.<BigDecimal>get("totalAmount"));

Predicate tenantScope =
    cb.equal(order.get("tenantId"), tenantId);

Predicate onlyPaid =
    cb.equal(order.get("status"), OrderStatus.PAID);

query.multiselect(
    customer.get("id").alias("customerId"),
    revenue.alias("revenue")
);

query.where(cb.and(tenantScope, onlyPaid));
query.groupBy(customer.get("id"));
query.having(cb.greaterThan(
    revenue,
    new BigDecimal("10000000")
));
```

Here `revenue` is an Expression belonging to the **current query**. If another report with a different root needs it, recreate `cb.sum(otherRoot.get("totalAmount"))`. Never carry the `revenue` expression from this report into another.

### 23.1. WHERE and HAVING Are Not Interchangeable

- `WHERE` applies conditions before grouping.
- `HAVING` applies conditions after aggregation.
- A predicate on `sum(totalAmount)` normally belongs in `HAVING`.
- A predicate on `status` to include only PAID orders normally belongs in `WHERE`.

If a helper mixes both into one list and passes them to `where`, the report will be wrong or rejected by SQL.

## 24. Sorting and Pagination Must Use Expressions from the Right Root

A data query might need:

```java
dataQuery.orderBy(
    cb.desc(dataRoot.get("createdAt")),
    cb.desc(dataRoot.get("id"))
);
```

The count query does not need `ORDER BY`. Never copy `Order` objects from the data query to the count query, and do not add sorting inside filter helpers.

When the user selects a sort field, whitelist the key and resolve the `Path` from the current root:

```java
static jakarta.persistence.criteria.Order sortOrder(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        String field,
        boolean ascending) {

    String attribute = switch (field) {
        case "created" -> "createdAt";
        case "total" -> "totalAmount";
        case "id" -> "id";
        default -> "createdAt";
    };

    Expression<?> path = root.get(attribute);

    return ascending ? cb.asc(path) : cb.desc(path);
}
```

Reusing the mapping logic from client key to attribute name is safe. Never store a pre-built `Order` containing a `Path` and apply it to another query.

### 24.1. Stable Pagination

When sorting by `createdAt`, multiple orders can share the same timestamp. Add `id` as a tie-breaker so results remain stable across pages.

```java
dataQuery.orderBy(
    cb.desc(dataRoot.get("createdAt")),
    cb.desc(dataRoot.get("id"))
);
```

The count query does not paginate, so it needs neither `setMaxResults` nor ordering.

## 25. Separating Filter Logic and Fetch Plans When Fetch Joins Are Present

A data query might fetch the to-one customer for display:

```java
Root<PurchaseOrder> root = dataQuery.from(PurchaseOrder.class);

root.fetch("customer", JoinType.INNER);

List<Predicate> predicates =
    OrderFilters.rootPredicates(
        cb, root, filter, tenantId
    );

dataQuery.select(root)
         .where(predicates.toArray(Predicate[]::new));
```

Count query:

```java
Root<PurchaseOrder> root =
    countQuery.from(PurchaseOrder.class);

List<Predicate> predicates =
    OrderFilters.rootPredicates(
        cb, root, filter, tenantId
    );

countQuery.select(cb.count(root))
          .where(predicates.toArray(Predicate[]::new));
```

Count **does not** need `root.fetch("customer")` when the goal is only counting roots. Fetch joins usually assume the owner entity appears in the selection; adding them to a count query can cause exceptions or unnecessary SQL.

### 25.1. Filter Joins and Fetch Joins Have Different Roles

- `root.join("customer")`: allows referencing customer attributes in filters/grouping/ordering.
- `root.fetch("customer")`: requests loading customer per the fetch plan.
- `EntityGraph`: another way to declare associations to fetch without mixing them directly into filter logic.

Do not cast `Fetch` to `Join` just to use it in `WHERE` when standard API constructs work. Relying on provider-specific behavior reduces portability and can break on Hibernate upgrades.

## 26. Reusing Filters via `EXISTS` Instead of Collection Joins

Suppose you need orders containing SKU `"A-001"`. Joining `order.lines` can multiply rows when multiple lines match. `EXISTS` expresses the goal more cleanly:

```java
static Predicate containsSku(
        CriteriaBuilder cb,
        CriteriaQuery<?> outerQuery,
        Root<PurchaseOrder> order,
        String sku) {

    Subquery<Long> sq = outerQuery.subquery(Long.class);
    Root<OrderLine> line = sq.from(OrderLine.class);

    sq.select(cb.literal(1L))
      .where(
          cb.equal(line.get("order").get("id"), order.get("id")),
          cb.equal(line.get("sku"), sku)
      );

    return cb.exists(sq);
}
```

Data query:

```java
Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);

Predicate skuFilter =
    containsSku(cb, dataQuery, dataRoot, "A-001");
```

Count query:

```java
Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

Predicate skuCountFilter =
    containsSku(cb, countQuery, countRoot, "A-001");
```

One helper works in both places, yet **creates a new subquery each time**, bound to the respective outer query. This example is key because the filter requires `CriteriaQuery<?>` as well as `Root`.

### 26.1. Can `CommonAbstractCriteria` Be Used?

Some Criteria APIs accept the shared supertype `CommonAbstractCriteria` for queries and subqueries. When designing general helpers, you can consider it to create subqueries from the appropriate parent. Verify exact signatures and overloads against your Jakarta Persistence version; for SELECT data/count queries, accepting `CriteriaQuery<?>` is clear and sufficient.

## 27. Applying the Same Filters to Projections, Aggregates, and EXISTS

Not every query returns entities. Reuse here means **conditions with identical semantics**, while selections differ:

| Use Case | Selection | Filter Logic |
|---|---|---|
| Order list | `select(root)` | OrderFilter + tenant |
| Order count | `count(root)` | OrderFilter + tenant |
| DTO page | `cb.construct(...)` | OrderFilter + tenant |
| Total revenue | `sum(root.totalAmount)` | OrderFilter + tenant |
| Existence check | `select(root.id)` with `setMaxResults(1)` | OrderFilter + tenant |
| Bulk update | `CriteriaUpdate` | Compatible helper adjusted for DML API/semantics |

Avoid putting `select`, `orderBy`, and `fetch` inside filter helpers. When filter logic is shared across different query types, design appropriate factories per query kind.

### 27.1. Group Counting Is Not Just Swapping `select`

If a data query uses `groupBy(customer.id)` and `having(sum > threshold)`, the total page count is the number of matching **groups**, not the number of orders. `cb.count(root)` would count orders rather than groups.

In that case, the count query must be designed specifically (e.g., via subquery/derived query or another aggregate query depending on JPA/Hibernate/DBMS), not merely calling `rootPredicates` with `count(root)`.

## 28. Notes on CriteriaUpdate and CriteriaDelete

Bulk DML Criteria uses a different API from SELECT:

```java
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> updateRoot =
    update.from(PurchaseOrder.class);
```

Pure root filters can be abstracted over `Root`/`Path`, yet bulk queries have **different constraints**: standard JPA bulk updates/deletes typically allow only a single root and do not support JOINs like normal SELECTs. You may need valid subqueries or root-field conditions depending on provider and DBMS.

Do not write a helper that unconditionally calls:

```java
root.join("customer", JoinType.INNER)
```

assuming it works inside every `CriteriaUpdate` or `CriteriaDelete`.

### 28.1. Tenant-Scoped Bulk Update Example

```java
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root =
    update.from(PurchaseOrder.class);

update.set("status", OrderStatus.CANCELLED);

update.where(
    cb.equal(root.get("tenantId"), currentTenantId),
    cb.equal(root.get("status"), OrderStatus.NEW),
    cb.lessThan(
        root.<Instant>get("createdAt"),
        cutoff
    )
);

int changed = em.createQuery(update).executeUpdate();
```

Here fresh predicates are built from `updateRoot`—**never** copied from a SELECT query. The tenant condition remains mandatory.

### 28.2. Bulk DML Has Persistence Context Side Effects

`CriteriaUpdate` and `CriteriaDelete` execute SQL directly. Managed entities already in the persistence context can become stale; per-entity lifecycle callbacks, dirty checking, and optimistic version semantics do not run automatically like editing individual managed instances.

After bulk DML, decide whether to flush/clear/refresh rather than continuing to use stale state unaware that the database changed.

## 29. Static Metamodel Improves Attribute Name Safety, Not Scope

The static metamodel provides typed attributes:

```java
// PurchaseOrder_ is generated by the annotation processor.
root.get(PurchaseOrder_.status)
root.get(PurchaseOrder_.totalAmount)
root.get(PurchaseOrder_.createdAt)
```

Advantages:

- Reduces field-name typos.
- Clearer type information.
- Safer IDE refactoring.

However:

```java
Path<OrderStatus> p = dataRoot.get(PurchaseOrder_.status);
```

`p` **still belongs to `dataRoot`**. The metamodel only changes how attributes are referenced; it does not make paths query-independent.

Right way:

```java
Predicate dataP =
    cb.equal(dataRoot.get(PurchaseOrder_.status), OrderStatus.PAID);

Predicate countP =
    cb.equal(countRoot.get(PurchaseOrder_.status), OrderStatus.PAID);
```

Keep type-safe metadata, and build fresh expressions on each root.

## 30. Never Share a Mutable CriteriaQuery Across Requests or Threads

A Criteria query is configured using methods like `select`, `where`, `orderBy`, `groupBy`, and `having`. Building a query mutates the query tree.

Never hold a `CriteriaQuery` in a singleton and let HTTP requests overwrite its filters:

```java
// Anti-pattern
private final CriteriaQuery<PurchaseOrder> sharedQuery;
```

Especially never share an `EntityManager` across threads; EntityManager/Session is not designed for concurrent access.

Safe approach:

- Store immutable **filter objects/values**.
- Store **helper functions** or `Specification`s that build fresh nodes.
- Create separate `CriteriaQuery`, `Root`, `Join`, and `Predicate` instances per operation.
- Keep join registries/query contexts scoped to building a single query.
- Never let stateful Criteria objects leak into multi-request field caches.

Leave query plan caching to Hibernate/JDBC/DBMS layers rather than trying to use a mutable Criteria tree as a service-level "plan cache".

## 31. Common Scope Errors in Hibernate

When translating Criteria to SQM/SQL AST, Hibernate may throw errors mentioning:

- Unable to resolve path or alias.
- Could not locate table group for a `NavigablePath`.
- Root/From does not belong to the current query scope.
- Copy context already registered a node.
- Cannot determine SQL table reference for path.
- Count query contains a fetch join whose owner is not in the selection.
- Duplicate selection alias or incompatible projection.

These errors do not always come from predicate reuse—they can also arise from bad mappings, complex dynamic joins, or behavior changes across Hibernate versions. Still, whenever an error appears right after a refactor to "share predicates between data and count", inspect **where every `Root`, `Path`, `Join`, and `Predicate` came from** first.

### 31.1. Reading Logs by Layer

| Layer | Symptom | What to Check |
|---|---|---|
| Criteria construction | Property/attribute does not exist | Java field names, static metamodel |
| Semantic query model | Invalid Path/From scope | Which root does the predicate reference? |
| SQL AST translation | Missing TableGroup/alias | Do joins/paths belong to this query? |
| JDBC/SQL | Missing SQL alias, syntax error | Hibernate-generated SQL and Dialect |
| Business results | Count mismatches data, duplicate roots | Join cardinality, distinct/exists |
| Performance | N+1, join multiplication | SQL statement counts, result rows, fetch plan |

### 31.2. Systematic Investigation Steps

1. Identify whether the data query or count query is failing.
2. Trace each `Root` created and the query that owns it.
3. Check which root each helper receives.
4. Check whether any predicate was stored in a field or cached lambda output.
5. Verify joins are created from the right root with the right join type.
6. Verify subqueries are created from the current outer query.
7. Check whether `where(...)` was called multiple times, dropping earlier conditions.
8. Inspect Hibernate's generated SQL if execution reached the SQL stage.
9. Re-run integration tests with multi-child and multi-tenant fixtures.
10. Separate query-scope bugs from mapping/DBMS issues.

Never rename aliases via `root.alias(...)` to "fix" a predicate bound to the wrong root; that addresses the wrong layer.

## 32. Testing Reusable Helpers

A test suite should verify both query results and consistency across query types.

Illustrative fixture:

| Order ID | Tenant | Status | Customer | Total |
|---|---|---|---|---:|
| 1 | 10 | PAID | An | 500 |
| 2 | 10 | SHIPPED | An | 800 |
| 3 | 10 | NEW | Bình | 200 |
| 4 | 20 | PAID | Cường | 1000 |
| 5 | 10 | PAID | An | 600 |

With filter `tenant = 10`, `statuses = {PAID, SHIPPED}`, `minTotal = 500`:

- Data query must return IDs 1, 2, 5.
- Count query must return 3.
- Total revenue aggregate must be 1,900 in sample units.
- Tenant 20's order must never appear despite matching status.
- When sorted, order must be deterministic.

### 32.1. Testing Data/Count Consistency

```java
@Test
void dataAndCountUseSameFilters() {
    OrderFilter filter = new OrderFilter(
        Set.of(OrderStatus.PAID, OrderStatus.SHIPPED),
        new BigDecimal("500"),
        null, null, null, null
    );

    List<PurchaseOrder> data =
        repository.findPage(filter, 10L, 0, 100);

    long count =
        repository.countOrders(filter, 10L);

    assertEquals(3L, count);
    assertEquals(3, data.size());
}
```

Here `repository` is a custom repository implementing the `findPage`/`countOrders` methods shown earlier, not built-in `JpaRepository` methods.

### 32.2. Testing Filters with Joins

Add tests for `customerName` and `active` status:

- Data query joins customer.
- Count query builds its own separate join.
- Never reuses the old `Join`.
- If joining to-many, check distinct/count accuracy.
- When applying `LEFT JOIN` and `ON`, check that childless customers are kept when required.

### 32.3. Testing Subquery Scope

Invoke `hasPaidOrder` in both data and count queries; test against customers with multiple PAID orders, one order, zero orders, and orders in another tenant.

This test confirms both that the helper creates fresh subqueries and that `EXISTS` prevents multiple children from inflating root counts.

### 32.4. Testing Against Real Hibernate and Target DBMS

Mocking `CriteriaBuilder` makes tests complex without proving SQL translates cleanly. For alias/scope bugs, run integration tests against real Hibernate and a suitable database. H2 can catch some query model errors, yet does not guarantee identical production SQL Dialects.

## 33. Logging and Inspecting SQL to Catch Wrong Aliases

In dev/test, enable:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.generate_statistics=true
```

Or use the Hibernate/JDBC proxy logging categories appropriate for your version.

When inspecting SQL:

- Does the data query have the right tenant/status/date conditions?
- Does the count query have identical filter logic?
- Do table aliases in `WHERE` belong to `FROM/JOIN`?
- Are customer or line joins duplicated?
- Are `DISTINCT`/`EXISTS` used when needed to avoid duplicate roots?
- Does the count query have any extraneous fetch joins?
- Are unexpected lazy secondary queries firing?

SQL aliases are generated by Hibernate and can change across upgrades. **Never write tests asserting exact alias strings like `po1_0`** when your goal is testing semantics. Verify results and SQL structure instead.

## 34. Optimizing Without Sacrificing Correctness

Reusing filters impacts performance in two ways:

- **Positive:** cuts copy-paste, keeps data/count consistent, prefers `EXISTS` over duplicate joins, controls query shape.
- **Negative if misused:** helpers unconditionally add joins/fetches, slow down counts, multiply SQL rows, or drop tenant predicates.

A query with fewer lines of Java does not automatically emit less SQL or run faster.

### 34.1. N+1 Is Not Fixed Merely by Reusing Predicates

If the data query returns `PurchaseOrder` with lazy `customer` and code loops:

```java
for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getFullName());
}
```

N+1 can still happen. That is independent of reusing filter predicates correctly. Choose a fetch plan or DTO projection suited to the endpoint.

### 34.2. Count Queries Can Be Costly Even Though They Return One Long

A count query with `EXISTS` or multi-table joins and filters may need heavy scans/aggregations. Use proper execution plans and indexes. Never gauge cost by the 1-row result size.

### 34.3. Measure per Request

Track SQL statement counts, rows returned/scanned, entity/collection loads, and p95 latency. After refactoring predicate helpers, re-run correctness tests **and** benchmark key scenarios.

## 35. Practice Exercise A — Fixing a Shared Predicate Bug

The following code is broken:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> data =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> a = data.from(PurchaseOrder.class);

Predicate filter =
    cb.equal(a.get("status"), OrderStatus.PAID);

data.select(a).where(filter);

CriteriaQuery<Long> count = cb.createQuery(Long.class);
Root<PurchaseOrder> b = count.from(PurchaseOrder.class);

count.select(cb.count(b)).where(filter);
```

**Requirements:**

1. Explain which root `filter` belongs to.
2. Explain why passing `filter` to the count query violates scope.
3. Write a helper accepting `CriteriaBuilder`, `Root<PurchaseOrder>`, and status.
4. Invoke the helper separately for `a` and `b`.
5. Explain why `a.alias("x")` and `b.alias("x")` do not fix the bug.

**Suggested solution:**

```java
static Predicate statusEquals(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        OrderStatus status) {
    return cb.equal(root.get("status"), status);
}

data.where(statusEquals(cb, a, OrderStatus.PAID));

count.where(statusEquals(cb, b, OrderStatus.PAID));
```

Reuse lives in the function, not in the `Predicate` instance.

## 36. Practice Exercise B — Two Filters Sharing a Customer Join

You have two filters:

- `customer.fullName` contains a string.
- `customer.active = true`.

**Questions:**

1. If each helper calls `root.join("customer")`, what SQL issue can occur?
2. Why should you not store the join in a singleton repository field?
3. How do you reuse the join within one query without sharing it with the count query?
4. If you switch to `LEFT JOIN` yet place `active = true` in `WHERE`, are customers lacking the association preserved?

**Hint:** Use an `OrderJoins` registry per root/query. Create one registry in the data query and a fresh registry in the count query. Match join type and `ON`/`WHERE` placement to exact semantics.

## 37. Practice Exercise C — Reusing an EXISTS Subquery

**Requirement:** Create a helper `hasSku(cb, outerQuery, outerRoot, sku)` using `EXISTS` to check whether an order has at least one line matching the requested SKU.

Use the helper in:

- A data query returning `PurchaseOrder` list.
- A count query returning total orders.
- An ID-fetching query for bulk operations.

**Questions:**

1. Why does the helper need `outerQuery`?
2. Why should you not cache `Subquery` across queries?
3. Why can `EXISTS` prevent root multiplication caused by to-many joins?
4. Where should the `tenantId` condition be applied?

**Hint:** Each query builds its own `Subquery` using the subquery's line root and the passed outer order root. The tenant guard must belong to mandatory policy rather than depending on client inputs.

## 38. Practice Exercise D — Data/Count with Empty Conditions

Suppose a filter has `statuses = []` and `minTotal = null`.

**Requirement:** State three possible policies clearly:

- `null` means skip the filter.
- Empty list means no valid values, so return empty.
- Or the API returns an input error for empty lists.

**Questions:**

1. What does `cb.disjunction()` mean?
2. If the data query returns empty while the count query skips empty lists, what bug does the user see?
3. Why is an immutable filter object helpful?
4. Why should you not pass raw JSON filters directly into a singleton Predicate cache?

**Hint:** Pick one consistent semantics inside the shared helper for both data and count. Filter data is reusable; Predicates must be freshly built per root.

## 39. Practice Exercise E — Distinguishing ON and WHERE

Requirement: count PAID orders for all customers, including customers with 0 PAID orders.

**Questions:**

1. Why is `LEFT JOIN` required?
2. Should `status=PAID` go in `ON` or `WHERE`?
3. If a helper returns a Predicate and it gets put in `WHERE`, what wrong result occurs?
4. Does counting `order.id` give 0 when there are no PAID rows?
5. Which fields must be in `GROUP BY` per DBMS and selection?

**Hint:** Use `leftJoin.on(status=PAID)` and `groupBy(customer.id)`. Count `paidOrders.id`; unmatched rows have NULL on the child side, so `count(child.id)` yields 0. If customer name is also selected, include it in `GROUP BY` per SQL/DBMS rules.

## 40. Helper Design Decision Table

| Need | What to Reuse | What Never to Keep |
|---|---|---|
| Status/amount/date filters | Predicate-building function + filter values | `Predicate` bound to an old root |
| Data/count sharing filters | Builder function taking a fresh root | `Root`/`Path` from the data query |
| Two filters sharing a customer join | Query-local join registry | `Join` in a singleton/global |
| Filtering with EXISTS | Function creating a fresh `Subquery` on outer query | `Subquery` from another query |
| Client-driven field sorting | Whitelist + `Order`-building function | `Order` bound to an old path |
| DTO projection | Function building selection on a fresh root | `Selection` from another query |
| Aggregates | Aggregate recipe on a fresh root | Aggregate `Expression` from another query |
| Multi-tenant authorization | Trusted tenant value + guard factory | Predicate cache skipping tenant |
| Spring Data Specification | Lambda/specification creating nodes per call | Already-built `toPredicate` output |
| CriteriaUpdate/Delete | Adapted filter semantics per DML API | Joins/fetches from SELECT queries |

## 41. Summary

In the Hibernate Criteria API, each `CriteriaQuery` is its own query tree. `Root`, `Path`, `Join`, `Predicate`, `Subquery`, and many `Expression` objects live inside that tree and derive meaning from the **data source and scope** in which they were created. Assigning matching alias names never makes nodes from different queries interchangeable.

Safe design rests on these principles:

1. **Reuse rules, never Criteria nodes** created from another root or query.
2. Use **immutable filter objects** to hold normalized conditions and values.
3. Use **predicate factories** receiving the current query's `CriteriaBuilder` and `Root`.
4. Create a **separate join registry per query**, never holding Joins globally.
5. For `EXISTS`, create a **fresh subquery from the current outer query** and correlate against its outer root.
6. Keep **WHERE**, **ON**, **HAVING**, selections, fetches, and ordering distinct because each has different semantics.
7. Build **data and count queries separately**, never copying roots, predicates, or fetches between them.
8. Manage **to-many cardinality**, duplicate roots, and `countDistinct` or `EXISTS` where needed.
9. With Spring Data JPA, reuse **`Specification` lambdas**, never cached `Predicate` outputs.
10. Keep **tenant/authorization guards** mandatory on every query path, including counts and bulk DML.
11. Never share `EntityManager` or mutable `CriteriaQuery` objects across requests/threads.
12. Use the static metamodel to prevent attribute-name mistakes, while remembering it **does not alter scope**.
13. Measure SQL/result semantics on real Hibernate/DBMS setups and test data/count consistency.

When refactoring dynamic queries, success is not merely "fewer lines of code." What matters is that **every condition points to the right root, the right join, and the right query**, that data/count/aggregate queries reflect the exact same business rule, and that no data ever leaks outside permitted read or write boundaries.
