# Joins, Fetching, Subqueries, and Existence Conditions

The Jakarta Persistence Criteria API allows constructing queries using Java objects instead of concatenating JPQL/HQL strings. When search screen filters vary with user input, the Criteria API helps build controlled conditions combining **joins**, **fetch plans**, **subqueries**, `exists`, and `not exists`, while using parameter binding and entity metadata.

The crucial skill is not merely knowing how to call `root.join()` or `query.subquery()`, but distinguishing these intentions:

- **Join**: links tables/associations to filter, select, sort, or group data.
- **Fetch**: specifies which associations should be initialized when entities are returned, avoiding unwanted lazy loading.
- **Subquery**: represents a nested query inside another query.
- **`EXISTS` / `NOT EXISTS`**: checks for the existence or non-existence of matching rows, usually without needing child rows in the result.
- **Dynamic predicates**: adds conditions only when the user actually supplies a filter, rather than maintaining many separate query strings.

A `Join` and a `Fetch` are not the same Java object type in the Criteria API. Nor does a `LEFT JOIN` automatically guarantee all root entities are preserved if `WHERE` subsequently contains a `NULL`-excluding condition. When joining collections, one order can appear across multiple SQL rows; when fetching collections alongside pagination, database-level pagination may no longer apply effectively. This lesson moves from the baseline model through query combinations and testing to avoid those pitfalls.

## 1. Example Model: Orders, Customers, and Order Lines

Suppose a sales system has:

```text
Customer 1 ───── 0..* PurchaseOrder
                       |
                       | 1 ───── 0..* OrderLine
                       |
                    optional customer
```

Business rules:

- A `PurchaseOrder` may not yet be assigned a `Customer`; `customer_id` is allowed to be `NULL`.
- An order has many `OrderLine` items.
- Each `OrderLine` belongs to one order.
- The search screen can filter by status, date range, customer name, product, total amount, and whether matching line items exist or not.

Sample entities:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

enum OrderStatus {
    DRAFT, CONFIRMED, PAID, CANCELLED
}

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
}

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal total;

    @ManyToOne(fetch = FetchType.LAZY, optional = true)
    @JoinColumn(name = "customer_id", nullable = true)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public BigDecimal getTotal() { return total; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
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
    public PurchaseOrder getOrder() { return order; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
```

The query code fragments below assume an `EntityManager em` open within an appropriate transaction or unit of work. The examples omit full `EntityManagerFactory` bootstrapping, migrations, and seed data.

## 2. Sample Data for Analyzing Results

Suppose the database contains:

**customers**

| id | name | email |
| --- | --- | --- |
| 1 | An | an@example.org |
| 2 | Bình | binh@example.org |

**purchase_orders**

| id | status | customer_id | total |
| --- | --- | --- | ---: |
| 10 | PAID | 1 | 120.00 |
| 11 | DRAFT | NULL | 0.00 |
| 12 | CONFIRMED | 2 | 300.00 |
| 13 | PAID | NULL | 75.00 |

**order_lines**

| id | order_id | sku | quantity |
| --- | --- | --- | ---: |
| 101 | 10 | SKU-A | 2 |
| 102 | 10 | SKU-B | 1 |
| 103 | 12 | SKU-A | 4 |
| 104 | 13 | SKU-C | 3 |

When asking for "all orders", we expect four records: 10, 11, 12, 13.

When asking for "orders with at least one SKU-A line", we expect orders 10 and 12.

When asking for "orders with no line items", we expect order 11.

When asking for "orders with no customer", we expect orders 11 and 13.

This dataset makes it easy to catch discrepancies with `INNER JOIN`, `LEFT JOIN`, `WHERE`, row duplication, and existence conditions.

## 3. Core Structure of a CriteriaQuery

A query fetching all orders:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root = cq.from(PurchaseOrder.class);

cq.select(root)
  .orderBy(cb.asc(root.get("id")));

List<PurchaseOrder> result = em.createQuery(cq).getResultList();
```

Components:

| Component | Meaning |
| --- | --- |
| `CriteriaBuilder` | Factory creating `Predicate`, `Expression`, queries, and operations |
| `CriteriaQuery<T>` | Describes a query returning type `T` |
| `Root<T>` | Root entity in `FROM` |
| `Path<T>` | Attribute path from a root or join |
| `Expression<T>` | Typed expression |
| `Predicate` | Boolean/logical query condition |
| `Join<Z, X>` | Association join from `Z` to `X` |
| `Fetch<Z, X>` | Request to fetch an association |
| `Subquery<T>` | Subquery returning an expression of type `T` |
| `TypedQuery<T>` | Query capable of binding parameters and executing |

JPQL equivalent:

```jpql
select o
from PurchaseOrder o
order by o.id
```

In Criteria, `root.get("id")` points to the **Java property** name, not necessarily the SQL column name.

### 3.1. Dynamic Queries Do Not Mean Free SQL

The Criteria API is still analyzed and translated to SQL by Hibernate. If an application builds a query with 20 joins and several correlated subqueries, the database still has to execute all those joins and filters. Criteria provides a structured construction model and type model; it does not automatically optimize every query.

## 4. Explicit `Join` in Criteria

To join `PurchaseOrder.customer`:

```java
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(order)
  .where(cb.equal(customer.get("name"), "An"));

List<PurchaseOrder> result = em.createQuery(cq).getResultList();
```

JPQL equivalent:

```jpql
select o
from PurchaseOrder o
join o.customer c
where c.name = 'An'
```

Illustrative SQL:

```sql
select o.*
from purchase_orders o
join customers c on c.id = o.customer_id
where c.name = ?;
```

`JoinType.INNER` excludes orders that have no matching customer row.

### 4.1. Choosing the Join Type

Jakarta Criteria defines `JoinType.INNER`, `JoinType.LEFT`, and `JoinType.RIGHT`.

```java
order.join("customer", JoinType.INNER);
order.join("customer", JoinType.LEFT);
```

`RIGHT` is defined by the API, but portability and support vary unevenly across providers; in business queries it is usually simpler to swap the root or use `LEFT JOIN`.

To join a collection:

```java
Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);
```

Each line row is joined to its owning order, so an order with multiple lines can appear across multiple SQL result rows.

### 4.2. `root.join("customer")` Defaults to Inner

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer");
```

Per the Criteria API, the overload without `JoinType` uses an **inner join**.

If the association is nullable and orders without a customer must be retained, explicitly specify `JoinType.LEFT`.

## 5. Optional Associations and `LEFT JOIN`

The mapping:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
private Customer customer;
```

allows an order to have no customer. However, the query must decide whether to retain it.

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

cq.multiselect(order, customer);
```

That `multiselect` snippet applies when `CriteriaQuery` is declared with an appropriate tuple/`Object[]` type; for `CriteriaQuery<PurchaseOrder>`, simply write:

```java
cq.select(order);
```

A complete example returning `Tuple`:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

cq.multiselect(
    order.alias("order"),
    customer.alias("customer")
);

List<Tuple> rows = em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    PurchaseOrder o = row.get("order", PurchaseOrder.class);
    Customer c = row.get("customer", Customer.class); // Can be null.
}
```

With the sample data, all four orders appear. Orders 11 and 13 have `customer = null`.

**`optional = true` does not automatically pick `LEFT JOIN` in every Criteria query.** It describes that the association may be missing; the query itself must express whether to preserve root rows.

## 6. The `LEFT JOIN` Combined with `WHERE` Trap

Suppose you need to return all orders, but attach customer information only if the customer's name is "An".

Writing:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

cq.select(order)
  .where(cb.equal(customer.get("name"), "An"));
```

Even though the join is LEFT, `WHERE c.name = 'An'` drops rows where `c.name` is null or different from "An". Only order 10 remains.

Equivalent SQL:

```sql
select o.*
from purchase_orders o
left join customers c on c.id = o.customer_id
where c.name = 'An';
```

Orders without a customer produce rows with `c.name = NULL`; the expression `NULL = 'An'` evaluates to UNKNOWN, so `WHERE` filters them out.

### 6.1. Put Conditions in `ON` If You Want to Keep the Root

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

customer.on(cb.equal(customer.get("name"), "An"));

cq.multiselect(order, customer);
```

With an appropriate `CriteriaQuery<Tuple>`, the result can be:

| Order | Customer alias |
| --- | --- |
| 10 | An |
| 11 | null |
| 12 | null (Bình does not satisfy the ON condition) |
| 13 | null |

Illustrative SQL:

```sql
select o.*, c.*
from purchase_orders o
left join customers c
  on c.id = o.customer_id
 and c.name = 'An';
```

**Distinguish two business requirements:**

- "Fetch only orders whose customer is named An" → `INNER JOIN` or `LEFT JOIN` + `WHERE` (if intentional).
- "Fetch every order, but only join customer when named An" → `LEFT JOIN` + `ON` condition.

Do not move every predicate from WHERE to ON out of habit; determine whether the condition filters the **root** or the **right side of the join**.

### 6.2. `OR customer IS NULL` Is Not Quite Equivalent to ON

```java
cq.where(cb.or(
    cb.equal(customer.get("name"), "An"),
    cb.isNull(customer.get("id"))
));
```

This keeps orders without a customer and orders with customer An, but **does not keep orders with customer Bình**. By contrast, `ON c.name = 'An'` keeps Bình's order while leaving its customer alias unjoined.

## 7. Multi-Level Joins

Suppose Customer has an optional `Address address`:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
private Address address;
```

To retain all orders regardless of missing customer or address:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

Join<Customer, Address> address =
    customer.join("address", JoinType.LEFT);
```

If written as:

```java
Join<Customer, Address> address =
    customer.join("address", JoinType.INNER);
```

then the inner join at the second level can exclude orders that lack an address. A left join at the first hop does not automatically make subsequent joins left joins.

### 7.1. Path Navigation Can Create Implicit Joins

```java
order.get("customer").get("name")
```

is navigation across an association. Hibernate/JPA may need to create an implicit join to reach the `name` attribute. That path can carry inner-join semantics, making it unsuitable when explicit control over optional associations is required.

When null behavior matters, prefer explicit `join("customer", JoinType.LEFT)` and use the alias `customer.get("name")`.

### 7.2. Reading a Foreign Key Does Not Always Require Joining the Target Table

When comparing against a customer entity or identifier, Hibernate can use the mapped FK without fully joining the `customers` table:

```java
cq.where(cb.equal(order.get("customer"), customerEntity));
```

The resulting SQL depends on the mapping, dialect, and provider. Do not deduce JOIN counts from the number of dots in source code; inspect actual SQL when optimizing.

## 8. Collection Joins and Root Duplication

An order has two lines. When joining:

```java
Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

cq.select(order)
  .where(cb.equal(line.get("sku"), "SKU-A"));
```

If an order has multiple lines satisfying the condition, SQL can return **multiple rows for the same order**.

With the sample data:

```sql
select o.*
from purchase_orders o
join order_lines l on l.order_id = o.id
where l.sku = 'SKU-A';
```

orders 10 and 12 are expected. If order 10 had two SKU-A lines, the SQL result could repeat order 10.

### 8.1. `distinct(true)`

When you only want unique root entities:

```java
cq.select(order)
  .distinct(true)
  .where(cb.equal(line.get("sku"), "SKU-A"));
```

`distinct(true)` requests deduplication of query results per Criteria semantics. The SQL shape, entity deduplication mechanism, and pagination impact depend on the provider, query shape, and version.

Do not interpret `distinct(true)` as guaranteeing "the database never processes duplicate rows." A to-many join can still generate multiple SQL rows before reduction.

### 8.2. `countDistinct` for Count Queries

When you need the total number of orders matching a collection join condition:

```java
CriteriaQuery<Long> countQuery = cb.createQuery(Long.class);
Root<PurchaseOrder> order = countQuery.from(PurchaseOrder.class);

Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

countQuery.select(cb.countDistinct(order.get("id")))
          .where(cb.equal(line.get("sku"), "SKU-A"));
```

`cb.count(order)` after a join can count **joined rows**, not unique orders. If one order has multiple lines, the total count will be wrong for pagination.

### 8.3. Counting Distinct Is Not Free

`COUNT(DISTINCT ...)` can force the database to deduplicate. If the question is merely "does an order have at least one matching line?", correlated `EXISTS` usually expresses the intent properly and avoids inflating root rows.

## 9. `Join` and `Fetch` Are Two Different APIs

A frequent point of confusion:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);
```

and:

```java
Fetch<PurchaseOrder, Customer> customerFetch =
    order.fetch("customer", JoinType.LEFT);
```

are not equivalent in API or meaning.

- `Join` is a part of the **query from which you can navigate attributes**, used in predicates, selections, and ordering.
- `Fetch` expresses a **fetch plan**: requesting that an association be initialized alongside its owning entity when the query returns.
- The `Fetch` interface **does not extend `Path`** and lacks `.get("name")` like `Join`.
- Do not cast `((Join<?, ?>) root.fetch(...))` as a portable solution; that relies on implementation specifics.
- A normal join does not promise `customer` has been fetched; a fetch join specifically aims to load the association.

### 9.1. `fetch()` Example for To-One

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
order.fetch("customer", JoinType.LEFT);

cq.select(order)
  .where(cb.equal(order.get("status"), OrderStatus.PAID));

List<PurchaseOrder> orders = em.createQuery(cq).getResultList();
```

Equivalent in HQL meaning:

```hql
select o
from PurchaseOrder o
left join fetch o.customer
where o.status = :status
```

Orders without a customer are still retained. For orders with a customer, the association is fetched per the plan; no separate lazy SELECT is needed merely to read `customer.name` in normal scenarios.

### 9.2. Do Not Fetch When Only Using an Association to Filter

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.where(cb.equal(customer.get("email"), emailParam));
```

If the query only filters by email and returns a DTO that does not use customer fields, `join()` is typically sufficient. Fetching unnecessarily wastes bandwidth and heap.

### 9.3. Do Not Treat `fetch()` as `join()` for Filtering

Some code tries:

```java
Join<PurchaseOrder, Customer> customer =
    (Join<PurchaseOrder, Customer>) order.fetch("customer");
```

This cast may or may not work depending on the provider implementation, but it is **not part of the standard Criteria API contract**. To filter, use `join`. To fetch, use `fetch`. If you need both, you may need two constructs or another approach like an `EntityGraph`/redesigned query; inspect the SQL to avoid duplicate joins.

## 10. Collection Fetching and N+1

Suppose you fetch 50 orders and then iterate:

```java
List<PurchaseOrder> orders = em.createQuery(cq).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
```

If `lines` is LAZY and uninitialized, Hibernate may emit an extra SELECT per order: **N+1**.

You can fetch the collection:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
order.fetch("lines", JoinType.LEFT);

cq.select(order).distinct(true);
```

HQL equivalent:

```hql
select distinct o
from PurchaseOrder o
left join fetch o.lines
```

Fetching collections loads child data in the initial query, but comes with trade-offs:

- One order with many lines produces many SQL rows.
- Fetching multiple collections simultaneously can cause Cartesian multiplication.
- `distinct(true)` deduplicates root results, without reducing all rows transferred over the network.
- Direct pagination on collection fetches may be performed in memory, trigger warnings, or fail depending on Hibernate settings and version.
- For large collections, hydrating all lines just to count them can be very expensive.

### 10.1. To-One Fetching Differs from To-Many Fetching

Fetching a to-one like `customer` generally does not multiply row counts per owner, making it easier to combine with pagination.

Fetching a to-many like `lines` produces multiple rows per order; you must consider cardinality and pagination.

### 10.2. Do Not Use Fetching to Replace Every Query Projection

If the API only needs:

```text
orderId, orderNumber, customerName, lineCount
```

then a DTO/projection query using `LEFT JOIN`, aggregation/grouping, or a subquery can be cheaper than fetching the whole entity graph.

## 11. Fetch Plans with EntityGraph

Beyond `root.fetch(...)`, Jakarta Persistence offers `EntityGraph` to specify associations to load.

Example:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = em.createQuery(cq)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

Entity graphs and Criteria predicates compose cleanly: Criteria chooses **which records**, while the graph hints/requests **which associations to fetch**.

Benefits:

- No need to force `Fetch` into `Join`.
- Fetch plans can be chosen per use case.
- A single Criteria query can be reused with different graphs.

Still, do not assume every graph always emits a single SQL JOIN; the provider may choose secondary selects or an appropriate fetch strategy. Inspect SQL on your exact Hibernate version.

## 12. Pagination: Why Collection Join Fetch Is a Trap

Suppose a screen shows 20 orders per page. If you write:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
order.fetch("lines", JoinType.LEFT);

List<PurchaseOrder> page = em.createQuery(cq)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

One order can correspond to multiple SQL rows. If the database applies `LIMIT 20` on SQL rows, one order with 30 lines risks consuming the row limit and truncating the collection or returning fewer roots than expected. To avoid corrupting the graph, Hibernate may perform pagination in memory or use other version-specific behavior.

**Do not use collection fetch directly in a pageable query without verifying actual behavior.**

### 12.1. Two-Phase Approach: Paginate IDs Then Fetch Data

**Phase 1:** find order IDs for the page, joining only what is needed for filtering/sorting.

```java
CriteriaQuery<Long> idQuery = cb.createQuery(Long.class);
Root<PurchaseOrder> order = idQuery.from(PurchaseOrder.class);

idQuery.select(order.get("id"))
       .orderBy(
           cb.desc(order.get("createdAt")),
           cb.desc(order.get("id"))
       );

List<Long> ids = em.createQuery(idQuery)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

**Phase 2:** fetch orders and lines for that set of IDs:

```java
if (ids.isEmpty()) {
    return List.of();
}

CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = dataQuery.from(PurchaseOrder.class);
order.fetch("lines", JoinType.LEFT);

dataQuery.select(order)
         .distinct(true)
         .where(order.get("id").in(ids));

List<PurchaseOrder> pageData =
    em.createQuery(dataQuery).getResultList();
```

Phase two does not automatically preserve the order of `ids`; if the UI needs exact page order, reorder results in Java by the ID positions from phase one or add an appropriate ORDER BY.

Also apply business filters, access permissions, and tenant conditions consistently across both phases, using appropriate transaction/isolation if a consistent snapshot between the ID query and data query is required.

### 12.2. Batch Fetching Is Also an Option

If you do not want to fetch the entire collection immediately:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@org.hibernate.annotations.BatchSize(size = 16)
private List<OrderLine> lines;
```

Batch fetching can group lazy collections of the same role in the persistence context, reducing N+1 without pulling collections into the root pagination SQL.

## 13. Dynamic Predicates: Add Filters Only When Provided

Suppose a screen has these filters:

```java
public record OrderFilter(
    OrderStatus status,
    Instant createdFrom,
    Instant createdTo,
    String customerName,
    BigDecimal minimumTotal,
    String sku,
    Boolean hasLines
) {}
```

Fields can be null, meaning the user did not enable that filter.

Construction:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

List<Predicate> predicates = new ArrayList<>();

if (filter.status() != null) {
    predicates.add(
        cb.equal(order.get("status"), filter.status())
    );
}

if (filter.createdFrom() != null) {
    predicates.add(
        cb.greaterThanOrEqualTo(
            order.<Instant>get("createdAt"),
            filter.createdFrom()
        )
    );
}

if (filter.createdTo() != null) {
    predicates.add(
        cb.lessThan(
            order.<Instant>get("createdAt"),
            filter.createdTo()
        )
    );
}

if (filter.minimumTotal() != null) {
    predicates.add(
        cb.greaterThanOrEqualTo(
            order.<BigDecimal>get("total"),
            filter.minimumTotal()
        )
    );
}

cq.select(order)
  .where(cb.and(predicates.toArray(Predicate[]::new)))
  .orderBy(
      cb.desc(order.get("createdAt")),
      cb.desc(order.get("id"))
  );

List<PurchaseOrder> result = em.createQuery(cq).getResultList();
```

This is the foundation of a dynamic Criteria query. Join and subquery conditions are added when needed.

### 13.1. `cb.conjunction()` and `cb.disjunction()`

- `cb.conjunction()` is a predicate always TRUE when it has no child conditions.
- `cb.disjunction()` is a predicate always FALSE when it has no child conditions.
- `cb.and()` with an empty array has TRUE semantics per JPA.
- `cb.or()` with an empty array has FALSE semantics.

When the user has selected no filters, `cb.and(empty)` permits returning all records **if business policy allows**. For screens requiring tenant isolation, always add a mandatory tenant predicate and never default to querying the whole system.

### 13.2. `NULL` and "No Filter" Are Different

If `filter.customerName() == null`, it can mean **do not filter by name**.

If the user wants to find orders **without a customer**, a separate filter option is required, e.g.:

```java
predicates.add(cb.isNull(order.get("customer")));
```

Do not use the same `null` parameter to represent both "skip filter" and "IS NULL", as those are two distinct query intents.

## 14. Dynamic Joins When Filtering by Customer

When the user supplies `customerName`, the query must join Customer:

```java
if (filter.customerName() != null
        && !filter.customerName().isBlank()) {

    Join<PurchaseOrder, Customer> customer =
        order.join("customer", JoinType.INNER);

    predicates.add(
        cb.equal(customer.get("name"), filter.customerName())
    );
}
```

Here `INNER` is used because the requirement is **only fetch orders whose customer has this exact name**. Orders without a customer naturally do not match.

If the UI wants to keep all orders and only show customer name when matching, that is a projection join with `LEFT + ON`, not a root-filtering predicate.

### 14.1. Do Not Join Unnecessarily

If `filter.customerName()` is blank, there is no need to create `join("customer")`. A smaller query is easier to understand and can save database cost.

A good query builder does not eagerly create every association join upfront and only decide later whether to use them, unless fetching/projection genuinely needs them.

### 14.2. With LIKE, Distinguish Wildcards from Literal Input

```java
ParameterExpression<String> namePattern =
    cb.parameter(String.class, "namePattern");

predicates.add(
    cb.like(cb.lower(customer.get("name")), namePattern)
);
```

Then bind:

```java
query.setParameter(
    "namePattern",
    "%" + filter.customerName().toLowerCase(Locale.ROOT) + "%"
);
```

This is substring matching where `%` and `_` act as SQL wildcards. If you want `%`/`_` in input treated as literal characters, escape them per `LIKE`/dialect rules and use the appropriate escape-character overload. Parameter binding prevents value injection but does not automatically escape wildcard semantics.

## 15. Reusing Joins Instead of Creating Duplicates

A query may need multiple conditions on the same association:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

predicates.add(cb.equal(customer.get("name"), name));
predicates.add(cb.equal(customer.get("email"), email));
```

This reuses the same aliased join.

If each helper instead calls:

```java
order.join("customer", JoinType.INNER);
```

the Criteria tree can contain multiple joins of the same association. Hibernate may optimize some cases, but you should not rely on the provider always merging joins with differing semantics.

A large query builder can pass `Join` through helpers or keep a map keyed by association path + join type + ON-condition policy. Never reuse an `INNER` join for a `LEFT` requirement if doing so breaks null semantics.

### 15.1. Joining the Same Collection with Multiple Conditions Can Change Meaning

Suppose you want orders with:

- One line having SKU-A.
- One line having quantity greater than 3.

A single join:

```java
Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

predicates.add(cb.equal(line.get("sku"), "SKU-A"));
predicates.add(cb.greaterThan(line.get("quantity"), 3));
```

requires **the same line** to have both SKU-A and quantity over 3.

If business rules allow the two conditions to match **two different lines**, a single join is wrong. You need two independent joins or two EXISTS subqueries with explicit semantics.

This is particularly important when building dynamic filters across multiple collection attributes.

## 16. Subqueries in the Criteria API

A subquery is a query nested inside a larger query. It can return a scalar or be used in `EXISTS`, `IN`, `ANY`, `ALL`, and other expressions per JPA/provider rules.

Example: find orders whose total exceeds the **average of all orders**.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Double> avgSubquery = cq.subquery(Double.class);
Root<PurchaseOrder> avgOrder =
    avgSubquery.from(PurchaseOrder.class);

avgSubquery.select(cb.avg(avgOrder.get("total")));

cq.select(order)
  .where(cb.greaterThan(
      order.<BigDecimal>get("total"),
      avgSubquery.as(BigDecimal.class)
  ));
```

This is an **illustration of a scalar subquery and type conversion**; `AVG` over `BigDecimal` is typically represented by CriteriaBuilder via `Expression<Double>`, though database/Hibernate type derivation and casting can vary. For currency comparisons needing strict precision, consider computing the threshold with an appropriate type or passing a precomputed `BigDecimal` threshold. Do not use this example as a mandatory financial formula.

A subquery is declared from `CriteriaQuery` or a parent subquery:

```java
Subquery<Long> sub = cq.subquery(Long.class);
```

It has its own root, joins, selection, predicates, and can reference/correlate outer query roots via the appropriate API.

### 16.1. Subqueries in JPQL/Criteria Have Placement Limits

Traditional Jakarta Persistence supports subqueries mainly in `WHERE` and `HAVING`; subqueries in `SELECT`/`FROM` may be extended by HQL/Hibernate but are not portable across all providers.

If you need a derived table in FROM or a lateral join, verify your Hibernate version/query language, or use mapped native SQL rather than assuming standard JPA Criteria supports it.

## 17. `EXISTS`: Finding Orders with at Least One Matching Line

Requirement: find all orders having at least one line with `sku = :sku`.

You could join the collection, but joining produces a row per matching line. `EXISTS` focuses directly on the question **"does one exist?"**.

Approach 1: use an independent root inside the subquery and compare FK/association against the outer root:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Integer> sub = cq.subquery(Integer.class);
Root<OrderLine> line = sub.from(OrderLine.class);

ParameterExpression<String> skuParam =
    cb.parameter(String.class, "sku");

sub.select(cb.literal(1))
   .where(
       cb.equal(line.get("order"), order),
       cb.equal(line.get("sku"), skuParam)
   );

cq.select(order)
  .where(cb.exists(sub))
  .orderBy(cb.asc(order.get("id")));

List<PurchaseOrder> results = em.createQuery(cq)
    .setParameter("sku", "SKU-A")
    .getResultList();
```

HQL equivalent:

```hql
select o
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o
      and l.sku = :sku
)
order by o.id
```

Illustrative SQL:

```sql
select o.*
from purchase_orders o
where exists (
    select 1
    from order_lines l
    where l.order_id = o.id
      and l.sku = ?
)
order by o.id;
```

Result with sample data: orders 10 and 12.

### 17.1. Why Use `select 1`?

In `EXISTS`, the database only needs to know whether the subquery returns at least one row. The value of the selected expression usually does not matter. `cb.literal(1)` is a concise, clear idiom.

`EXISTS` does not require returning individual `OrderLine` items to the main result. The database optimizer may use a semi-join strategy or stop after the first match, though the actual plan depends on the DBMS, indexes, statistics, and query shape.

### 17.2. `EXISTS` Does Not Automatically Make Every Query Faster

In some databases, `JOIN + DISTINCT`, `IN`, and `EXISTS` are transformed into similar plans by the optimizer. Never claim `EXISTS` is always faster; its primary advantage is **correct semantics without multiplying root results by matching child counts**.

## 18. Correlated Subqueries Using `correlate()`

The Criteria API can **correlate** a root or join from the outer query into the subquery:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Integer> sub = cq.subquery(Integer.class);

Root<PurchaseOrder> correlatedOrder =
    sub.correlate(order);

Join<PurchaseOrder, OrderLine> line =
    correlatedOrder.join("lines", JoinType.INNER);

sub.select(cb.literal(1))
   .where(
       cb.equal(line.get("sku"), "SKU-A")
   );

cq.select(order)
  .where(cb.exists(sub));
```

Model:

```text
Outer query:
  FROM PurchaseOrder order
           │
           │ correlate(order)
           ▼
Subquery:
  correlated PurchaseOrder order
           │
           └─ JOIN order.lines line
                   WHERE line.sku = 'SKU-A'
```

This directly expresses "for each order in the outer query, is there a matching line?".

### 18.1. Correlate Does Not Copy an Independent Query

`sub.correlate(order)` creates a correlated root within the subquery scope, linked to the outer root. It does not mean "copy the entire order result list into the subquery" in Java. Hibernate translates it into SQL correlated predicates/joins per required semantics.

You can correlate `Root`, `Join`, `CollectionJoin`, `SetJoin`, `ListJoin`, and `MapJoin` through their corresponding overloads in the Criteria API.

### 18.2. When to Use `correlate()`?

Use it when the subquery needs to traverse associations starting from an existing outer root/join. It lets the code mirror domain structure without manually comparing two roots via `cb.equal(line.get("order"), order)`.

Both approaches generally achieve identical semantics, though SQL shape/optimization may vary by provider.

## 19. `NOT EXISTS`: Finding Orders Without Line Items

Requirement: find orders with no `OrderLine`.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Integer> sub = cq.subquery(Integer.class);
Root<OrderLine> line = sub.from(OrderLine.class);

sub.select(cb.literal(1))
   .where(cb.equal(line.get("order"), order));

cq.select(order)
  .where(cb.not(cb.exists(sub)));
```

HQL equivalent:

```hql
select o
from PurchaseOrder o
where not exists (
    select 1
    from OrderLine l
    where l.order = o
)
```

Sample data result: order 11.

### 19.1. `NOT EXISTS` Differs from `NOT IN` When Nulls Are Present

In SQL, `NOT IN (subquery)` can produce unexpected results if the value set contains `NULL`, due to three-valued logic.

For example:

```sql
where o.id not in (select l.order_id from order_lines l)
```

if `order_id` contains null (in another schema), results may deviate from intuition.

`NOT EXISTS` with a correlated predicate clearly expresses "no matching child row exists" and avoids null traps.

Still, always verify correlation; an **uncorrelated `NOT EXISTS` subquery** can evaluate to the same boolean for every order, completely breaking the filter.

### 19.2. Left Join + `IS NULL` Is Another Option

```java
Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.LEFT);

cq.where(cb.isNull(line.get("id")));
```

This can express orders without lines, though caution is needed with extra join conditions or complex schemas. `NOT EXISTS` is usually clearer when the condition is the absence of **a set of child rows matching criteria**.

## 20. Finding Orders Without Any Banned SKU Lines

Requirement: no line uses a SKU in the banned list.

```java
Subquery<Integer> sub = cq.subquery(Integer.class);
Root<OrderLine> line = sub.from(OrderLine.class);

sub.select(cb.literal(1))
   .where(
       cb.equal(line.get("order"), order),
       line.get("sku").in(bannedSkus)
   );

Predicate noBannedSku = cb.not(cb.exists(sub));
```

Key point: `NOT EXISTS` checks across all child rows for the disallowed property. It **differs** from:

```java
Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

cb.notEqual(line.get("sku"), "SKU-X");
```

An order containing both SKU-X and SKU-A still has the SKU-A line satisfying `<> SKU-X`, so the join + `notEqual` query can **return an order containing SKU-X**, violating the intent.

To negate "any bad line exists", use `NOT EXISTS` over the set of bad lines.

### 20.1. Empty `IN` Lists

If `bannedSkus` is empty, the application must define semantics:

- No SKUs are banned → skip the filter, every order is valid.
- If the UI treats an empty list as invalid input → return a validation error.

Never pass an empty collection into `IN` assuming every DBMS/provider handles it identically; SQL `IN ()` can be invalid in some dialects/versions.

## 21. Two Existence Conditions Across Two Different Lines

Requirement: orders having at least one SKU-A line **and** at least one SKU-B line.

A single join with:

```java
cb.and(
    cb.equal(line.get("sku"), "SKU-A"),
    cb.equal(line.get("sku"), "SKU-B")
)
```

cannot be true for one line with a single `sku` value.

Approach using two independent subqueries:

```java
Subquery<Integer> hasA = cq.subquery(Integer.class);
Root<OrderLine> lineA = hasA.from(OrderLine.class);

hasA.select(cb.literal(1))
    .where(
        cb.equal(lineA.get("order"), order),
        cb.equal(lineA.get("sku"), "SKU-A")
    );

Subquery<Integer> hasB = cq.subquery(Integer.class);
Root<OrderLine> lineB = hasB.from(OrderLine.class);

hasB.select(cb.literal(1))
    .where(
        cb.equal(lineB.get("order"), order),
        cb.equal(lineB.get("sku"), "SKU-B")
    );

cq.where(
    cb.and(
        cb.exists(hasA),
        cb.exists(hasB)
    )
);
```

This allows the two conditions to be satisfied by **two different line items**.

If business rules require a single line to satisfy two different conditions, only then is one join or one EXISTS combining predicates on the same alias right.

## 22. Comparing `EXISTS`, Joins, and `COUNT`

Three ways to express an existence requirement:

**Join + DISTINCT:**

```java
Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

cq.select(order).distinct(true)
  .where(cb.equal(line.get("sku"), sku));
```

**Correlated EXISTS:**

```java
Subquery<Integer> sub = cq.subquery(Integer.class);
Root<OrderLine> line = sub.from(OrderLine.class);

sub.select(cb.literal(1))
   .where(
       cb.equal(line.get("order"), order),
       cb.equal(line.get("sku"), sku)
   );

cq.select(order).where(cb.exists(sub));
```

**Correlated COUNT:**

```java
Subquery<Long> sub = cq.subquery(Long.class);
Root<OrderLine> line = sub.from(OrderLine.class);

sub.select(cb.count(line))
   .where(
       cb.equal(line.get("order"), order),
       cb.equal(line.get("sku"), sku)
   );

cq.where(cb.greaterThan(sub, 0L));
```

`EXISTS` usually expresses the intent best when you only need a yes/no boolean. `COUNT` fits when you need **how many** items; joins fit when you need to **project child attributes** or filter/sort by children.

Databases may optimize these forms into similar plans. Choose the right semantics first, then measure performance.

## 23. Subqueries with Scalar Aggregates

Requirement: find orders whose total is **greater than the average order total**.

Example with a scalar query on numeric types:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Double> avgSub = cq.subquery(Double.class);
Root<PurchaseOrder> other = avgSub.from(PurchaseOrder.class);

avgSub.select(cb.avg(other.<BigDecimal>get("total")));

cq.select(order)
  .where(cb.gt(
      order.<BigDecimal>get("total"),
      avgSub
  ));
```

`cb.gt(Expression<? extends Number>, Expression<? extends Number>)` works for numeric expressions. `AVG` in Criteria returns `Expression<Double>` even when the money column uses `BigDecimal`; if financial logic is sensitive to precision, consider how the threshold/numeric type is computed in the DB. Do not arbitrarily convert all money fields to `double`.

### 23.1. Per-Customer Subquery

Requirement: find the order with the largest total among each customer's orders.

A correlated query comparing total to `max(total)`:

```java
Subquery<BigDecimal> maxSub =
    cq.subquery(BigDecimal.class);

Root<PurchaseOrder> other =
    maxSub.from(PurchaseOrder.class);

maxSub.select(
    cb.greatest(other.<BigDecimal>get("total"))
).where(
    cb.equal(other.get("customer"), order.get("customer"))
);

cq.where(
    cb.equal(order.get("total"), maxSub)
);
```

Considerations:

- Orders with `customer = NULL` must not accidentally be grouped into a synthetic null customer group.
- If two orders tie for the highest total, the query may return both.
- If you need exactly one latest order per customer, add tie-breakers such as `createdAt`/`id`, or use an appropriate window function.
- The database optimizer will need an index on customer/total if run on large datasets.

This is an example of correlated aggregate comparison, not a promise of an optimal SQL plan on every DBMS.

## 24. Subqueries with `IN`

Requirement: fetch orders whose customer belongs to the set of customers with emails under a given domain.

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Long> customerIds =
    cq.subquery(Long.class);
Root<Customer> customer =
    customerIds.from(Customer.class);

customerIds.select(customer.get("id"))
           .where(
               cb.like(
                   customer.get("email"),
                   "%@example.org"
               )
           );

cq.select(order)
  .where(order.get("customer").get("id").in(customerIds));
```

Illustrative example. Navigating `order.get("customer").get("id")` may be optimized by the provider using the FK, or may carry join semantics. For nullable associations, orders without a customer do not match the ID set.

If you need certainty about join semantics and portability, use an explicit join or compare the association against subquery/entity IDs per the mapping.

### 24.1. `IN` or `EXISTS`?

- `IN`: expresses membership in a set of values.
- `EXISTS`: expresses at least one row matching a correlation.
- `JOIN`: brings related entities into the query and allows selecting/sorting their attributes.

Results may be equivalent in many cases, but `NULL` and duplicate semantics differ. Never replace `NOT EXISTS` with `NOT IN` without accounting for nulls.

## 25. Standard Collection Functions: `isEmpty`, `isMember`, `size`

CriteriaBuilder has expressions for collection associations:

```java
cb.isEmpty(order.get("lines"))
cb.isNotEmpty(order.get("lines"))
cb.size(order.get("lines"))
```

Depending on overloads/typing, the static metamodel makes type checking easier:

```java
cb.isEmpty(order.get(PurchaseOrder_.lines));
```

In string-based Criteria, if the compiler cannot infer `Expression<Collection<E>>`, declare a properly generic path or use a join/subquery.

Example:

```java
cq.where(cb.isEmpty(order.get("lines")));
```

The intent is finding orders with no lines. The provider may translate it to `NOT EXISTS` or equivalent SQL.

### 25.1. `isMember`

If you have an `OrderLine targetLine` entity:

```java
cb.isMember(targetLine, order.get("lines"))
```

expresses element membership in the collection. However, you must understand managed/detached entity identity semantics and collection types. In many cases, querying by FK/order ID or `EXISTS` is clearer.

### 25.2. When to Use Collection Functions vs. Subqueries?

`isEmpty` is very concise for checking empty collections. `EXISTS` is useful when predicates are needed on the child, e.g., lines with SKU-A and quantity over 2. `size` is useful when needing counts, though it can generate correlated counts; if paging, counting, or aggregating across many rows, check the SQL and query plan.

## 26. Static Metamodel Enables Compile-Time Attribute Name Checking

String-based Criteria:

```java
order.get("customer")
order.get("status")
order.join("lines")
```

is error-prone if a Java field is renamed and a string is missed.

The Jakarta Persistence Static Metamodel can be generated by an annotation processor:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join(PurchaseOrder_.customer, JoinType.LEFT);

Predicate paid =
    cb.equal(order.get(PurchaseOrder_.status), OrderStatus.PAID);

Join<PurchaseOrder, OrderLine> line =
    order.join(PurchaseOrder_.lines, JoinType.INNER);
```

Classes `PurchaseOrder_`, `Customer_`, and `OrderLine_` are generated metamodel classes; they do not appear automatically if the project has not configured the annotation processor.

With Hibernate's annotation processor, artifacts and Gradle/Maven setup must match your Hibernate/Jakarta Persistence version. Not everyone has to use the static metamodel, but in codebases with many dynamic queries it makes refactoring safer.

### 26.1. Static Metamodel Does Not Change SQL Semantics

Even with a type-safe join:

```java
order.join(PurchaseOrder_.customer, JoinType.LEFT);
```

placing a predicate on customer attributes in WHERE can still exclude null rows. Type safety does not guarantee business intent.

## 27. Composition with `Specification` in Spring Data JPA

Spring Data JPA provides the `Specification<T>` interface to package Criteria predicates into reusable pieces:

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

    public static Specification<PurchaseOrder> customerNamed(
            String name) {

        return (root, query, cb) -> {
            if (name == null || name.isBlank()) {
                return cb.conjunction();
            }

            Join<PurchaseOrder, Customer> customer =
                root.join("customer", JoinType.INNER);

            return cb.equal(customer.get("name"), name);
        };
    }

    public static Specification<PurchaseOrder> hasSku(
            String sku) {

        return (root, query, cb) -> {
            if (sku == null || sku.isBlank()) {
                return cb.conjunction();
            }

            Subquery<Integer> sq =
                query.subquery(Integer.class);
            Root<OrderLine> line =
                sq.from(OrderLine.class);

            sq.select(cb.literal(1))
              .where(
                  cb.equal(line.get("order"), root),
                  cb.equal(line.get("sku"), sku)
              );

            return cb.exists(sq);
        };
    }
}
```

Combining them:

```java
Specification<PurchaseOrder> spec =
    Specification.where(OrderSpecs.hasStatus(status))
        .and(OrderSpecs.customerNamed(customerName))
        .and(OrderSpecs.hasSku(sku));
```

**Version warning:** Some composition APIs like `Specification.where(...)` have changed or been deprecated across Spring Data JPA versions. In current versions, you can use `Specification.allOf(...)` or the composition style recommended by your version's documentation.

A newer Spring Data JPA example:

```java
Specification<PurchaseOrder> spec =
    Specification.allOf(
        OrderSpecs.hasStatus(status),
        OrderSpecs.customerNamed(customerName),
        OrderSpecs.hasSku(sku)
    );
```

`Specification` belongs to Spring Data JPA, not standard Jakarta Persistence. It wraps Criteria predicates, yet remains subject to all JPA/Hibernate rules for JOINs, DISTINCT, fetching, counts, and SQL.

### 27.1. Watch Out for Spring Data's Count Query

When calling repository pagination, Spring Data may generate a separate count query. A `Specification` that both adds `root.fetch("lines")` and serves the count query can cause semantic errors:

```text
count query does not select the owner entity
yet fetches an association of the owner
```

Better approach:

- Let `Specification` primarily describe **filter conditions**.
- Separate the data query's fetch plan via EntityGraph or a dedicated query.
- Use a separate count query when collection joins duplicate root rows.
- Check APIs such as `findAll(spec, countSpec, pageable)` if supported by your Spring Data JPA version.
- Avoid casting `Fetch` to `Join` inside Specifications.

## 28. Dynamic `Predicate`s, AND, OR, and Logical Parentheses

Suppose a filter requires:

```text
status = PAID
AND
(
    customer.name = 'An'
    OR
    total >= 500
)
```

Criteria:

```java
Predicate paid =
    cb.equal(order.get("status"), OrderStatus.PAID);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

Predicate byCustomer =
    cb.equal(customer.get("name"), "An");

Predicate highTotal =
    cb.greaterThanOrEqualTo(
        order.<BigDecimal>get("total"),
        new BigDecimal("500.00")
    );

cq.where(
    cb.and(
        paid,
        cb.or(byCustomer, highTotal)
    )
);
```

Use `cb.and`/`cb.or` with proper grouping; do not assume Java boolean operator precedence when combining Predicates in a list.

### 28.1. Null Semantics in OR

For orders without a customer:

```text
customer.name = 'An' → UNKNOWN
total >= 500        → TRUE or FALSE
```

If total is 500 or more, the OR expression evaluates to TRUE and the order is kept. If total is below 500, UNKNOWN OR FALSE yields UNKNOWN, which WHERE excludes. That is the desired semantics when the filter means "customer An or high total".

If business rules require keeping every order without a customer, add an explicit `isNull(customer)` condition rather than relying solely on LEFT JOIN.

## 29. Sorting by Optional Association Attributes

To sort orders by customer name while keeping orders without a customer:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

cq.orderBy(
    cb.asc(customer.get("name")),
    cb.asc(order.get("id"))
);
```

LEFT JOIN retains the root. However, where `NULL` appears in ORDER BY varies across DBMSs/dialects.

If the UI needs nulls last, you can use `CASE`:

```java
Expression<Integer> nullRank =
    cb.<Integer>selectCase()
      .when(cb.isNull(customer.get("id")), 1)
      .otherwise(0);

cq.orderBy(
    cb.asc(nullRank),
    cb.asc(customer.get("name")),
    cb.asc(order.get("id"))
);
```

This expresses:

```text
Has customer → rank 0
No customer  → rank 1
```

The `id` column serves as a tie-breaker so pagination order is deterministic, preventing records from shifting between pages when names match.

## 30. DTO Projections from Joins and Aggregates

Not every query needs a managed entity graph.

For example, an overview screen only needs order ID, customer name, and total:

```java
public record OrderRow(
    Long orderId,
    String customerName,
    BigDecimal total
) {}
```

Criteria constructor projection:

```java
CriteriaQuery<OrderRow> cq =
    cb.createQuery(OrderRow.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

cq.select(
    cb.construct(
        OrderRow.class,
        order.get("id"),
        customer.get("name"),
        order.get("total")
    )
);
```

If customer is null, `customerName` can be null in the record.

`cb.construct` requires a constructor matching the types and order of the expressions. For a record, Hibernate can invoke the canonical constructor according to the mapping. If the DB/JPA type of an aggregate does not match the constructor, the query can fail at runtime.

### 30.1. Do Not Fetch Associations in DTO Projections Unnecessarily

A projection query that explicitly selects the customer name column:

```java
customer.get("name")
```

does not need `order.fetch("customer")`. Fetch joins govern initializing associations on returned owner entities; DTO projections do not return managed root entities in the same way.

## 31. Grouping, HAVING, and Line Counts

Requirement: retrieve orders with two or more lines.

An approach using join + group:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

cq.multiselect(
      order.get("id").alias("orderId"),
      cb.count(line).alias("lineCount")
  )
  .groupBy(order.get("id"))
  .having(cb.ge(cb.count(line), 2L));
```

Sample data result: order 10 (two lines).

If you only need root entities matching a count threshold, a correlated count subquery or `cb.size(collection)` can be cleaner, avoiding `GROUP BY` over all entity attributes.

### 31.1. `HAVING` vs. `WHERE`

- `WHERE` filters individual joined rows before grouping.
- `HAVING` filters groups based on aggregates.

For example, "orders with at least two SKU-A lines" differs from "orders with at least two lines of any kind and one SKU-A line". Place the SKU predicate and aggregate count in the right clauses.

## 32. Security: Tenant Filters and User Data

Dynamic queries may contain optional filters, but **tenant/security scope must never be optional**.

```java
Predicate tenantScope =
    cb.equal(order.get("tenantId"), currentTenantId);

List<Predicate> predicates = new ArrayList<>();
predicates.add(tenantScope);
```

If `status`, `sku`, and `customerName` filters are omitted, the tenant scope must still apply.

A subquery on `OrderLine` must also ensure it cannot accidentally access cross-tenant data through an unsafe association/mapping. Even if `OrderLine` is tightly linked to an order via FK and tenant isolation is enforced in the schema/mapping, test the boundary; in complex multi-tenant systems, an explicit tenant predicate inside the subquery may be needed.

**Parameter binding** protects input values, but it does not perform authorization. A syntactically valid query can still return unauthorized data if access-control predicates are missing.

### 32.1. Never Use User-Supplied Attribute Names Directly

If an endpoint allows arbitrary sorting/filtering:

```java
order.get(requestedField)
```

where `requestedField` comes directly from the client, it can trigger unintended queries, runtime errors, or metadata leakage.

Use a whitelist:

```java
String sortProperty = switch (requestedSort) {
    case "date" -> "createdAt";
    case "total" -> "total";
    default -> "id";
};
```

Although the Criteria API does not easily concatenate raw SQL literals like strings, it does not replace controlling which fields users are permitted to query.

## 33. Performance: Choosing JOIN vs. EXISTS via Query Plans

A query can be expressed in several SQL forms. Performance depends on:

- Order and line counts.
- Association cardinality.
- Indexes on `order_lines.order_id`, `sku`, status, date.
- Predicate selectivity.
- Database statistics/cost model.
- Whether the SQL optimizer converts `EXISTS` into a semi-join.
- Number of rows to sort/deduplicate and fetch.
- Pagination and query plan strategy.

Metrics to inspect:

| Metric | Meaning |
| --- | --- |
| Number of SQL statements | N+1 or repeated queries |
| Total SQL rows | Whether to-many joins multiply data |
| Execution plan | Index scan, nested-loop, hash/semi-join, sort |
| Actual row counts | Whether optimizer estimates match reality |
| DB execution time | Real query cost |
| JVM heap/GC | Whether fetching entity graphs allocates excessive objects |
| Connection/transaction duration | Whether DB resources are held too long |

Example PostgreSQL index suited for EXISTS SKU:

```sql
CREATE INDEX idx_order_lines_order_sku
ON order_lines (order_id, sku);
```

For queries that mainly filter SKU first and then find owners, column order `(sku, order_id)` may fit better. Always examine real workloads and query plans instead of forcing one fixed index for all systems.

### 33.1. Avoid Accidentally Applying Functions to Filtered Columns

```java
cb.equal(cb.lower(customer.get("email")), normalizedEmail)
```

can reduce the effectiveness of a regular index on email. Consider a normalized column, expression index, collation, or case-insensitive data type depending on the DBMS.

## 34. Logging and Measuring SQL

Enable logging in development:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

With Spring Boot:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

You can enable Hibernate Statistics:

```properties
hibernate.generate_statistics=true
```

Example:

```java
org.hibernate.SessionFactory sf =
    em.getEntityManagerFactory()
      .unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics stats =
    sf.getStatistics();

System.out.println(stats.getPrepareStatementCount());
System.out.println(stats.getEntityFetchCount());
System.out.println(stats.getCollectionFetchCount());
```

SessionFactory-scoped statistics can be affected by tests running in parallel. To inspect SQL for a specific use case, isolate the test or use a `StatementInspector`/datasource proxy.

Do not enable bind parameter logging in production when data can contain private info, emails, tokens, or sensitive amounts.

## 35. Integration Tests: JOIN, EXISTS, and Concrete Results

A proper integration test must seed edge cases:

- Orders with and without a customer.
- Customers matching and not matching ON conditions.
- Orders without any lines.
- Orders with one matching line.
- Orders with multiple matching lines.
- Orders with both a banned line and a valid line.
- Two filter conditions requiring two different lines.
- Multiple orders sharing the same date/total to verify sorting and pagination.

### 35.1. Testing That LEFT JOIN Keeps Null-Customer Orders

```java
@Test
void leftJoinRetainsOrdersWithoutCustomer() {
    try (EntityManager em = emf.createEntityManager()) {
        CriteriaBuilder cb = em.getCriteriaBuilder();

        CriteriaQuery<PurchaseOrder> cq =
            cb.createQuery(PurchaseOrder.class);
        Root<PurchaseOrder> order =
            cq.from(PurchaseOrder.class);

        order.join("customer", JoinType.LEFT);
        cq.select(order).orderBy(cb.asc(order.get("id")));

        List<Long> ids = em.createQuery(cq).getResultList()
            .stream()
            .map(PurchaseOrder::getId)
            .toList();

        assertEquals(List.of(10L, 11L, 12L, 13L), ids);
    }
}
```

The test body assumes `emf` is provided by a fixture, the database is seeded with the sample data, and JUnit/Jakarta imports are present. If a test only asserts `size() == 4`, a wrong result set could coincidentally have four rows; comparing exact IDs is far more reliable.

### 35.2. Testing That EXISTS Avoids Duplicate Roots

```java
@Test
void existsFindsOrdersContainingSku() {
    try (EntityManager em = emf.createEntityManager()) {
        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<PurchaseOrder> cq =
            cb.createQuery(PurchaseOrder.class);

        Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

        Subquery<Integer> sq = cq.subquery(Integer.class);
        Root<OrderLine> line = sq.from(OrderLine.class);

        sq.select(cb.literal(1)).where(
            cb.equal(line.get("order"), order),
            cb.equal(line.get("sku"), "SKU-A")
        );

        cq.select(order)
          .where(cb.exists(sq))
          .orderBy(cb.asc(order.get("id")));

        List<Long> ids = em.createQuery(cq).getResultList()
            .stream()
            .map(PurchaseOrder::getId)
            .toList();

        assertEquals(List.of(10L, 12L), ids);
    }
}
```

If another SKU-A line is added to order 10, the EXISTS result still contains order 10 only once. This is an important test for semi-join semantics.

### 35.3. Testing NOT EXISTS for Empty Collections

```java
Subquery<Integer> sq = cq.subquery(Integer.class);
Root<OrderLine> line = sq.from(OrderLine.class);

sq.select(cb.literal(1))
  .where(cb.equal(line.get("order"), order));

cq.where(cb.not(cb.exists(sq)));
```

Expected: only order 11.

### 35.4. Testing ON vs. WHERE

With the sample data:

- `LEFT JOIN` + `ON customer.name = 'An'` keeps all four orders, with order 12's customer alias null.
- `LEFT JOIN` + `WHERE customer.name = 'An'` keeps only order 10.

Verify both `orderId` and `customerId`/alias so the two semantics are never confused.

## 36. Common Pitfalls

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Orders without customers vanish | Inner join or implicit association navigation | `JoinType.LEFT` when root must be kept |
| Already used LEFT yet null orders still disappear | Right-side predicate placed in WHERE | Move join filter to ON if matching business intent |
| `Root.fetch()` cannot call `.get()` | `Fetch` is not a `Path` | Use `Join` to filter; separate fetch/EntityGraph if needed |
| Casting Fetch to Join works locally but fails on other providers | Relies on implementation details | Avoid cast; separate fetch and filter clearly |
| Results contain duplicate orders | Joining a one-to-many collection | `distinct(true)` or EXISTS |
| Page count is larger than actual order count | `count(root)` after to-many join | `countDistinct(id)` or count via EXISTS |
| Collection fetch pagination is slow | SQL row multiplication / in-memory pagination | Fetch page IDs first then fetch, or batch fetching |
| `exists` returns all rows or zero rows | Forgot correlation to outer root | `sub.correlate(root)` or predicate `line.order = root` |
| `NOT IN` gives strange results | NULL in the subset | Consider `NOT EXISTS` with explicit correlation |
| Single line forced to match two independent filters | Reused same Join when business requires two children | Use two EXISTS or two joins with distinct semantics |
| Subquery scalar type error | `AVG`, `MAX`, cast, and type inference mismatch | Check Java/SQL types, use proper generics |
| `Specification` works for data query but fails on count | Fetch join inside Specification | Separate fetch plan and count logic |
| Sorting by customer drops null-customer orders | Inner join when sorting | LEFT join and handle NULL ordering |
| SQL has repeated joins | Helpers recreate joins on same path | Reuse created join, inspect SQL |
| Query is very slow despite short Criteria | Unsuitable DB plan/index/cardinality | `EXPLAIN`, measure rows and indexes |
| Query returns another tenant's data | Scope filter treated as optional | Add mandatory tenant/security predicate |
| Query passes on H2 but fails in production DB | Different dialect/isolation/SQL optimization | Integration test on target DBMS |

## 37. Design Workflow for a Dynamic Criteria Query

**Step 1 — Lock down the returned root set.** Is the root `PurchaseOrder` or `OrderLine`? If you need one row per order, prefer querying starting from order.

**Step 2 — Categorize conditions.** Scalar conditions on root, to-one conditions, child existence conditions, aggregate conditions, or child absence conditions?

**Step 3 — Determine join types.** For optional associations, must null roots be retained? If yes, use LEFT and check ON vs. WHERE placement.

**Step 4 — Separate joins from fetches.** Joins are for filtering/projection; fetches are for initializing associations. Never cast `Fetch` to `Join` out of convenience.

**Step 5 — Check row multiplication.** If joining to-many, do you need `distinct(true)`, count distinct, or EXISTS?

**Step 6 — Build dynamic predicates.** Add optional filters only when provided, while always adding mandatory tenant/security scope. Group AND/OR accurately.

**Step 7 — Use EXISTS/NOT EXISTS for existence conditions.** Ensure subqueries correlate to the root; when two distinct children are required, use two separate existence conditions.

**Step 8 — Choose the fetch plan.** If returning entities needing a to-one association, a fetch join can make sense. For large collections with pagination, consider two-phase fetching or batch fetching.

**Step 9 — Write a separate count query.** Do not reuse fetch joins in counts; if joining to-many, count distinct roots or switch the condition to EXISTS.

**Step 10 — Define pagination ordering.** Add a unique tie-breaker, e.g., `createdAt DESC, id DESC`; never depend on the database's natural order.

**Step 11 — Bind parameters and restrict fields.** Never concatenate raw user input into property names/query strings; use whitelists and validation.

**Step 12 — Test and measure.** Seed optional/null associations, empty collections, duplicate children, overlapping filters, multiple tenants, pagination, and large volumes. Inspect generated SQL and `EXPLAIN`.

## 38. Scenario Exercises

### Exercise 1 — Inner or Left?

An order has `customer = null`. Does the query:

```java
order.join("customer");
```

keep that order?

**Answer:** No. The overload without `JoinType` defaults to INNER, so orders without a matching customer are dropped.

### Exercise 2 — LEFT Join and WHERE

```java
Join<PurchaseOrder, Customer> c =
    order.join("customer", JoinType.LEFT);

cq.where(cb.equal(c.get("name"), "An"));
```

Do orders without a customer appear?

**Answer:** No. WHERE excludes rows where `c.name` is null.

### Exercise 3 — ON

You want all orders, joining customer only if named "An". How do you write it?

**Answer:**

```java
Join<PurchaseOrder, Customer> c =
    order.join("customer", JoinType.LEFT);
c.on(cb.equal(c.get("name"), "An"));
```

Select a `(order, c)` projection to observe that the customer alias can be null.

### Exercise 4 — Join or Fetch?

You want to filter by customer email: use `join` or `fetch`?

**Answer:** Use `join` so you can get `customer.get("email")` to build the predicate. Only use fetch if the returned entities need the association initialized.

### Exercise 5 — Why Doesn't `Fetch` Have `.get()`?

**Answer:** `Fetch` describes a fetch plan, not a `Path` subtype. Do not cast it to `Join` based on provider implementation; use `root.join(...)` or a separate EntityGraph/fetch.

### Exercise 6 — Duplicate Roots

An order has three lines with SKU-A. How many SQL rows can `join("lines")` combined with `where sku = 'SKU-A'` produce for that order?

**Answer:** Three. If you only need the unique order, use `distinct(true)` or correlated EXISTS.

### Exercise 7 — NOT EXISTS

You want to find orders with no lines at all. How do you write the condition?

**Answer:** A correlated subquery on `OrderLine` with `line.order = order`, then `cb.not(cb.exists(sub))`.

### Exercise 8 — Two Independent SKUs

You want orders having both SKU-A and SKU-B on **possibly two different lines**. Can you use one join and AND two equality checks?

**Answer:** No. One line cannot have two different SKUs. Use two EXISTS subqueries or separate joins with the appropriate semantics.

### Exercise 9 — Pagination Count

Using a join on lines, an order has five lines. How much does `cb.count(order)` count for that order?

**Answer:** Potentially five joined SQL rows. Use `cb.countDistinct(order.get("id"))` or count using EXISTS if the goal is order count.

### Exercise 10 — Specification Fetch

A `Specification` calls `root.fetch("lines")`, then Spring Data runs the count query and throws an error. Why?

**Answer:** A fetch join requires the owner entity in the selection, whereas the count query does not select the owner. Separate the fetch plan and count predicates.

### Exercise 11 — Paging IDs

Why separate a query for the page of IDs from a query fetching collections?

**Answer:** Pagination runs at the root-row level first, preventing collection fetch joins from multiplying SQL rows, skewing page sizes, or forcing Hibernate into in-memory pagination.

### Exercise 12 — Security

The user's filters are empty, so the builder uses `cb.conjunction()` and returns orders across all tenants. What went wrong?

**Answer:** The mandatory tenant/security predicate was skipped. Dynamic filters can be empty, but data access scope must never be empty.

### Exercise 13 — Correlation

An EXISTS subquery does not reference the outer order. What happens?

**Answer:** It can evaluate the same condition "is there any line in the system?" for every root instead of checking lines belonging to each order.

### Exercise 14 — Null Sort

You want to sort by customer name while retaining orders without a customer. Which join type should you use?

**Answer:** LEFT JOIN, then define NULL ordering/tie-breakers as required.

### Exercise 15 — Count or EXISTS?

You only need to know whether an order has at least one line with quantity over 10. Which expression should you prefer?

**Answer:** EXISTS with correlated predicate `line.quantity > 10`; it expresses the boolean intent directly and avoids multiplying root rows.

## 39. Official References

- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): Criteria API, joins, subqueries, outer join semantics, entity graphs, grouping, and query execution.
- [Jakarta Persistence 3.2 — `CriteriaBuilder`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/criteria/CriteriaBuilder.html): building predicates, `exists`, `countDistinct`, `isEmpty`, `like`, `construct`.
- [Jakarta Persistence 3.2 — `CriteriaQuery`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/criteria/CriteriaQuery.html): `select`, `multiselect`, `where`, `groupBy`, `having`, `distinct`, `orderBy`.
- [Jakarta Persistence 3.2 — `From`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/criteria/From.html): creating root joins and typed joins.
- [Jakarta Persistence 3.2 — `Join`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/criteria/Join.html): `on` and join types.
- [Jakarta Persistence 3.2 — `Fetch`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/criteria/Fetch.html): association fetching, distinct from `Join`.
- [Jakarta Persistence 3.2 — `Subquery`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/criteria/Subquery.html): correlated roots/joins and nested queries.
- [Hibernate ORM User Guide — Criteria](https://docs.hibernate.org/stable/orm/userguide/html_single/#criteria): Hibernate Criteria examples, typed queries, joins, subqueries, and query semantics.
- [Hibernate ORM User Guide — Fetching](https://docs.hibernate.org/stable/orm/userguide/html_single/#fetching): N+1, join fetching, batch fetching, and collection loading.
- [Hibernate ORM HQL Reference — Subqueries](https://docs.hibernate.org/stable/orm/querylanguage/html_single/#hql-subqueries): EXISTS, correlated subqueries, lateral, and derived-table features of HQL.
- [Spring Data JPA Reference — Specifications](https://docs.spring.io/spring-data/jpa/reference/jpa/specifications.html): `Specification`, composition, Criteria, and repository queries.
- [PostgreSQL Documentation — Subquery Expressions](https://www.postgresql.org/docs/current/functions-subquery.html): `EXISTS`, `IN`, `NOT IN`, `ANY`, `ALL`, and null semantics.

**Version scope:** Examples use `jakarta.persistence.criteria.*` and modern Hibernate/JPA. Some extensions such as HQL lateral joins, derived roots, `Specification` composition overloads, or SQL rendering of `JOIN FETCH` depend on Hibernate/Spring Data/DBMS versions. Cross-check against your project's actual stack and generated SQL.

## Conclusion

**Joins, fetches, subqueries, and `EXISTS` answer different questions** in the Criteria API. `Join` connects associations for filtering/selecting data; `Fetch` specifies which associations to load with an entity; subqueries represent nested queries; and `EXISTS`/`NOT EXISTS` express the presence or absence of matching child rows without forcing root result multiplication.

For optional associations, choose INNER or LEFT depending on whether roots must be kept, and remember that predicates in WHERE can drop null rows despite a LEFT JOIN. With to-many joins, watch out for duplicate roots and counts; with collection fetching, avoid uncontrolled direct pagination. For dynamic filters, create only the joins and predicates needed, reuse joins with compatible semantics, always enforce tenant/security scope, and distinguish conditions on **the same child** from conditions across **different children**.

In real applications, good Criteria code is not the code with the fewest Java lines, but the code that accurately expresses invariants and result sets, generates measurable and explainable SQL, and has integration tests verifying null associations, empty collections, subquery correlation, root counts, pagination order, and performance.
