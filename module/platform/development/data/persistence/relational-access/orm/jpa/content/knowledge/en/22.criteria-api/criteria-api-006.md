# Designing Join and Fetch in the Criteria API Query Tree

In the JPA Criteria API, a query is not built by concatenating JPQL strings, but as a **Java object tree representing query structure**: `CriteriaQuery` holds the query, `Root` identifies the root entity, `Join` links associations to build conditions or projections, and `Fetch` requests loading related data alongside the selected entity.

These two calls look similar in shape, yet they **serve different purposes**:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

Fetch<PurchaseOrder, Customer> customerFetch =
    order.fetch("customer", JoinType.LEFT);
```

- `join(...)` adds a join node in the **query tree**, enabling access to attributes of the related entity inside `WHERE`, `SELECT`, `ORDER BY`, or other predicates.
- `fetch(...)` adds a node in the **query fetch graph**, instructing the provider to load the corresponding association alongside the entity result, helping manage lazy loading and N+1 risk.
- `Join` is a `Path` from which you can traverse to attributes; `Fetch` does not offer a `get(...)` method under the portable JPA contract.
- `JOIN` primarily affects the candidate rows matched; `FETCH JOIN` affects fetched state and the number of SQL rows processed.
- Unintentional overuse of `JOIN` or `FETCH` leads to wrong results, duplicated rows, over-fetching associations, or broken pagination.

> **Core principle:** Design the **Join tree** around filtering, joining, and projections needed by the query; design the **Fetch tree** around related data the application will read after executing the query. Both trees may start from the same `Root`, yet they must not be conflated.

This lesson belongs to the **Criteria API** chapter of the **Data Persistence Relational Access ORM JPA** module. It covers `jakarta.persistence.criteria` APIs, Java/JPQL/SQL examples, choosing `JoinType`, `on(...)`, multi-level joins, to-one/to-many fetches, count queries, DTOs, pagination, static metamodels, Criteria subqueries, and Hibernate considerations.

---

## 1. End-to-end data model

Suppose an order-management application has these relationships:

```text
Customer 1 ────── N PurchaseOrder 1 ────── N OrderLine
   │                     │                       │
   │                     │                       └──── N ── 1 Product
   │                     │
   └── id, region         └── status, totalAmount, createdAt
```

Business semantics:

- Each `PurchaseOrder` belongs to one `Customer`.
- Each `Customer` can have many `PurchaseOrder`s.
- Each `PurchaseOrder` has many `OrderLine`s.
- Each `OrderLine` references one `Product`.
- We need to search orders by status, customer region, product SKU, and time range; some screens also display customer details and line items.

Minimal mappings:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "region", nullable = false)
    private String region;

    @Column(name = "active", nullable = false)
    private boolean active;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
    public String getRegion() { return region; }
}
```

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}
```

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "product_name", nullable = false)
    private String name;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
```

And:

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

Classes retain only fields needed for this lesson. Business constructors, validation, versioning, and additional getters/setters are omitted. Java Criteria examples assume an active `EntityManager em` with a persistence context and matching imports from `jakarta.persistence.*` and `jakarta.persistence.criteria.*`.

### Database-level SQL schema

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL,
    region VARCHAR(30) NOT NULL,
    active BOOLEAN NOT NULL
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    product_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

JPQL and Criteria API use **Java entity and field names**, not raw SQL names such as `purchase_orders.customer_id`.

---

## 2. What nodes make up a Criteria Query tree?

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(order)
  .where(cb.equal(customer.get("region"), "HCM"));

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
```

Logical tree view:

```text
CriteriaQuery<PurchaseOrder>
│
├── FROM
│   └── Root<PurchaseOrder> order
│       └── Join<Customer> customer [INNER]
│
├── SELECT
│   └── order
│
└── WHERE
    └── customer.region = "HCM"
```

Equivalent JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.region = :region
```

In the Criteria snippet above, `"HCM"` is a literal expression created via `CriteriaBuilder`, not a raw JPQL string spliced into syntax. For request values, still prefer parameters for explicit typing and reuse:

```java
ParameterExpression<String> regionParam =
    cb.parameter(String.class, "region");

cq.where(cb.equal(customer.get("region"), regionParam));

List<PurchaseOrder> result = em.createQuery(cq)
    .setParameter("region", "HCM")
    .getResultList();
```

### Interface roles

| API | Role | Example |
|---|---|---|
| `CriteriaBuilder` | Builds conditions, expressions, functions, queries | `cb.equal(...)` |
| `CriteriaQuery<T>` | Defines SELECT, FROM, WHERE, GROUP BY, ORDER BY | `cq.select(order)` |
| `Root<T>` | Root entity in FROM | `cq.from(PurchaseOrder.class)` |
| `Join<Z, X>` | Links association from Z to X, usable as a path | `order.join("customer")` |
| `Fetch<Z, X>` | Requests loading association from Z to X | `order.fetch("customer")` |
| `Path<X>` | Attribute navigation path | `customer.get("region")` |
| `Predicate` | Boolean conditional expression | `cb.equal(...)` |
| `Selection<X>` | Expression selected in SELECT | `order.get("id")` |
| `Subquery<T>` | Nested query usable in conditions | `cq.subquery(Long.class)` |

Both `Root` and `Join` belong to the `From` hierarchy, so further joins can originate from them. `Fetch` lacks the full `Path/From` contract, so it handles data loading rather than replacing `Join` operations.

## 3. `join()` creates a relationship link for querying

A `Join` models a link from an entity already in FROM to one of its associations:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer");
```

For `From.join(String)`, the default join type is **INNER JOIN**. You can specify it explicitly:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);
```

From the `customer` node, you can navigate attributes:

```java
Predicate isHcm = cb.equal(
    customer.get("region"),
    "HCM"
);
```

or use them in `ORDER BY`:

```java
cq.orderBy(cb.asc(customer.get("displayName")));
```

or in projections:

```java
cq.multiselect(order.get("id"), customer.get("displayName"));
```

**There is no rule that a Join automatically initializes the related Java object.** An ordinary JOIN combines tables to satisfy query logic; the fetch strategy determines what associations get loaded onto returned entities.

## 4. `JoinType.INNER`: keeping only rows with matching links

Example finding orders belonging to customers in the HCM region:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(order)
  .where(cb.equal(customer.get("region"), "HCM"));

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

Illustrative SQL:

```sql
SELECT o.*
FROM purchase_orders o
INNER JOIN customers c ON c.id = o.customer_id
WHERE c.region = 'HCM';
```

With `INNER JOIN`:

- Unmatched outer rows are discarded.
- `c.region = 'HCM'` filters the matched set further.
- When `customer_id NOT NULL` holds a valid FK, every order has a customer, so an `INNER JOIN` on this association does not silently drop orders due to missing customers.
- With nullable associations, an `INNER JOIN` drops rows even without any extra predicate.

A crucial question before choosing `INNER`: **should business logic retain the root entity when the association is absent?**

## 5. `JoinType.LEFT`: preserving root entities when associations are absent

A `Customer` might have zero orders. Querying from `Customer`:

```java
CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

Join<Customer, PurchaseOrder> order =
    customer.join("orders", JoinType.LEFT);

cq.select(customer).distinct(true);
```

Illustrative SQL:

```sql
SELECT DISTINCT c.*
FROM customers c
LEFT JOIN purchase_orders o ON o.customer_id = c.id;
```

With `LEFT JOIN`:

- Customers without orders remain in the SQL result, with NULL values on the order side.
- Customers with multiple orders produce multiple **SQL rows**.
- `distinct(true)` expresses the intent to return each `Customer` once in an entity-result query; exact SQL `DISTINCT`/deduplication details depend on the provider.

There is no reason to add a `LEFT JOIN` just to fetch all customers if order data/conditions are unused; `SELECT c FROM Customer c` is simpler and moves less data.

### Join type comparison

| Type | When association is missing | Typical use case |
|---|---|---|
| `INNER` | Root entity may be dropped | Association must exist and match filters |
| `LEFT` | Left-side entity is preserved | Root entity needed even when association is absent |
| `RIGHT` | Right-side entity is preserved | Present in `JoinType`, but provider support varies; usually avoid for portability |

For portable JPA Criteria queries across providers, **`INNER`** and **`LEFT`** are the primary choices to prefer.

## 6. Major trap: `LEFT JOIN` with a `WHERE` clause dropping unmatched rows

Requirement: "Return **all** active Customers, even if they have no PAID orders; if they have PAID orders, use that information."

Wrong for keeping every active Customer:

```java
Root<Customer> customer = cq.from(Customer.class);

Join<Customer, PurchaseOrder> order =
    customer.join("orders", JoinType.LEFT);

cq.where(
    cb.isTrue(customer.get("active")),
    cb.equal(order.get("status"), OrderStatus.PAID)
);
```

Logical SQL:

```sql
LEFT JOIN purchase_orders o ON ...
WHERE c.active = TRUE AND o.status = 'PAID'
```

For customers without PAID orders, `o.status` is NULL or fails `PAID`, so `WHERE` eliminates the row. The query behaves much like an `INNER JOIN` on status.

### Right way to preserve left rows: place predicates in ON

Criteria API supports `Join.on(...)`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

Join<Customer, PurchaseOrder> paidOrder =
    customer.join("orders", JoinType.LEFT);

paidOrder.on(
    cb.equal(paidOrder.get("status"), OrderStatus.PAID)
);

cq.select(customer)
  .distinct(true)
  .where(cb.isTrue(customer.get("active")));
```

Logical SQL:

```sql
FROM customers c
LEFT JOIN purchase_orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID'
WHERE c.active = TRUE
```

Semantics:

- `ON` decides **which right-side rows qualify for the join match**.
- `WHERE` decides **which rows remain in the overall result**.
- Active customers without PAID orders remain because the join is `LEFT`.

**Where a predicate is placed matters as much as choosing `JoinType`.**

## 7. Using `LEFT JOIN ... ON ... IS NULL` to find absent data

Find Customers who **have no PAID orders**:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

Join<Customer, PurchaseOrder> paidOrder =
    customer.join("orders", JoinType.LEFT);

paidOrder.on(
    cb.equal(paidOrder.get("status"), OrderStatus.PAID)
);

cq.select(customer)
  .where(cb.isNull(paidOrder.get("id")));
```

How it works:

1. `LEFT JOIN` matches only `PAID` orders.
2. If no `PAID` order matches, the order columns are `NULL`.
3. `paidOrder.id IS NULL` keeps precisely those customers lacking `PAID` orders.

Another way to write this is `NOT EXISTS` with a correlated subquery:

```jpql
SELECT c FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paidStatus
)
```

When the goal is strictly checking "no association matching a predicate exists", `NOT EXISTS` is often clearer and avoids join row multiplication. Both can yield good plans depending on indexes and databases; neither is universally faster.

### Mind nullable fields

In an anti-join, testing `paidOrder.id IS NULL` is semantically safe when the order ID is always `NOT NULL`. Checking a nullable field such as `paidOrder.description IS NULL` is not equivalent: an order row that exists with a `NULL` description would also match.

## 8. `Join.on(...)` differs from `CriteriaQuery.where(...)`

Both accept `Predicate`, yet they attach to **different nodes in the tree**.

```java
Join<Customer, PurchaseOrder> order =
    customer.join("orders", JoinType.LEFT);

// Join condition predicate:
order.on(cb.equal(order.get("status"), OrderStatus.PAID));

// Query-wide predicate:
cq.where(cb.isTrue(customer.get("active")));
```

Logical tree:

```text
Root<Customer> customer
└── Join<PurchaseOrder> order [LEFT]
    └── ON: order.status = PAID

CriteriaQuery
└── WHERE: customer.active = true
```

In SQL, moving predicates between `ON` and `WHERE` **does not always preserve results**, especially with outer joins.

### `on()` is not a tool to filter fetched collections

`on()` belongs on `Join` to control join matching. `Fetch` **has no portable `on()` API**, and trying to use a filtered fetch join to populate a partial collection is generally unsafe for managed entity/collection state.

To filter root entities by child criteria, use `join` or `EXISTS`. To retrieve filtered child data, use a DTO/projection or a dedicated query instead of pretending a partially filtered fetch collection represents the full relationship.

## 9. Single-level and multi-level Joins

To find orders containing Product SKU `"SKU-123"`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

Join<OrderLine, Product> product =
    line.join("product", JoinType.INNER);

cq.select(order)
  .distinct(true)
  .where(cb.equal(product.get("sku"), "SKU-123"));

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
```

Tree:

```text
PurchaseOrder [Root]
└── lines [Join<OrderLine>, INNER]
    └── product [Join<Product>, INNER]
        └── sku [Path<String>]
```

Equivalent JPQL:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
JOIN l.product p
WHERE p.sku = :sku
```

Note:

- `line` is `Join<PurchaseOrder, OrderLine>`.
- `product` is `Join<OrderLine, Product>`, created **from `line`**, not directly from `order`.
- Use Java field names `"lines"`, `"product"`, `"sku"`.
- One order may have multiple lines matching the same SKU, causing an ordinary join to produce multiple SQL rows per order; `distinct(true)` expresses one order per result entry.

A common mistake is writing `order.join("product")` when `PurchaseOrder` has no `product` field. Join paths must follow actual associations in the mapping.

## 10. Joining does not mean the association is fetched

Consider the query:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(order)
  .where(cb.equal(customer.get("region"), "HCM"));
```

The query needs `customers.region` to filter, so the database joins the Customer table. Yet after receiving `PurchaseOrder`:

```java
for (PurchaseOrder item : results) {
    System.out.println(item.getCustomer().getDisplayName());
}
```

if `PurchaseOrder.customer` is mapped `LAZY`, the provider may still need to fetch each `Customer` individually because an ordinary join does not require initializing the association into a fully fetched Java object. **N+1 SELECTs** can occur, especially across orders belonging to different customers.

One way to view it:

```text
JOIN:
  SQL can reference the Customer table to filter/order/project,
  yet PurchaseOrder.customer is not necessarily initialized.

FETCH:
  The query instructs JPA to load Customer together with PurchaseOrder
  so reading its attributes later avoids separate lazy loads.
```

"Filtering by `customer.region`" and "displaying `customer.displayName`" are two separate concerns. When **both** are required, design both conditions and the fetch plan explicitly.

## 11. `fetch()`: loading associations together with the selected entity

Example loading `PurchaseOrder` along with `Customer`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

order.fetch("customer", JoinType.INNER);

cq.select(order)
  .where(cb.equal(order.get("status"), OrderStatus.PAID));

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
```

Equivalent in JPQL intent:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.status = :status
```

Here, `fetch` populates `Customer` as part of **the loaded state of `PurchaseOrder`**. When code subsequently reads `order.getCustomer().getDisplayName()` in normal context, extra SELECTs to initialize that `Customer` are avoided.

However, lazy loading can still trigger on other associations; fetching `customer` does not automatically fetch every association on `Customer` or `Order`.

### Prefer `LAZY` mappings and choose fetching per use case

A common mapping:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

does not prevent using `fetch()`. On the contrary, `LAZY` mappings allow routine queries to skip `Customer` when unneeded, while queries requiring `Customer` specify fetching explicitly.

With `EAGER` mappings, the provider ensures the association loads as eagerly required, possibly via a join or secondary SELECTs. Never assume `join()` forces `EAGER` loading inside a single SQL statement.

## 12. `Fetch` is not a `Join` supporting `get()`

Compare interfaces:

```java
Join<PurchaseOrder, Customer> customerJoin =
    order.join("customer", JoinType.LEFT);

Path<String> region = customerJoin.get("region");
```

Valid because `Join` is a `Path`/`From`.

Meanwhile:

```java
Fetch<PurchaseOrder, Customer> customerFetch =
    order.fetch("customer", JoinType.LEFT);

// Not part of the portable JPA API:
// customerFetch.get("region");
```

Some online snippets cast `(Join<?, ?>) fetch`, which happens to work in a particular Hibernate version. That relies on an **implementation detail**, outside the portable JPA Criteria contract.

**Never cast `Fetch` to `Join` to build predicates in portable code.** If you need predicates on `Customer` attributes, create a normal `Join`, or use an `EntityGraph`/separate fetch plan.

## 13. Combining `join()` for filtering and `fetch()` for loading

A query needs to:

- retrieve `PurchaseOrder`s for customers in HCM;
- also load `Customer` for display.

Both intents can be expressed clearly:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customerForFilter =
    order.join("customer", JoinType.INNER);

order.fetch("customer", JoinType.INNER);

cq.select(order)
  .where(cb.equal(
      customerForFilter.get("region"), "HCM"
  ));
```

Structurally, one `Join` serves the predicate and one `Fetch` drives loading. Depending on provider version and dialect, the provider may emit two joins or coalesce them. Never assume the generated SQL is guaranteed to contain only one `JOIN`.

### When should goals be separated?

- Need only **filtering** without reading `Customer` later: use `join` only.
- Need only **loading** `Customer` without filtering on its attributes: use `fetch` only.
- Need both: combine `join` + `fetch`, or use `join` to filter plus an `EntityGraph` to load.

Evaluate these options against real generated SQL. "One fewer Java call" does not automatically mean less SQL or more accurate results.

## 14. Two trees originating from the same Root

The cleanest mental model separates the **condition tree** from the **fetch tree**:

```text
CriteriaQuery<PurchaseOrder>
└── Root<PurchaseOrder> order
    ├── JOIN graph
    │   └── customer [INNER]
    │       └── region -> WHERE condition
    │
    └── FETCH graph
        └── customer [INNER]
            └── loaded with order
```

A query may have only one branch, or both.

This prevents two common false assumptions:

1. **"It is joined, so `Customer` definitely isn't lazy."** False for an ordinary join.
2. **"It is fetched, so I can use `Fetch` to filter any attribute."** False under the portable `Fetch` API.

Good query tree design answers two independent questions: **what criteria filter the results?** and **what data needs to be loaded for this use case?**

## 15. Multi-level fetching: from OrderLine to Product

An order details screen requires:

- `PurchaseOrder`;
- its `OrderLine`s;
- the `Product` on each line.

You can fetch across multiple levels:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Fetch<PurchaseOrder, OrderLine> lineFetch =
    order.fetch("lines", JoinType.LEFT);

lineFetch.fetch("product", JoinType.LEFT);

cq.select(order)
  .distinct(true)
  .where(cb.equal(order.get("id"), orderId));

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

Fetch tree:

```text
PurchaseOrder [Root]
└── lines [Fetch<OrderLine>, LEFT]
    └── product [Fetch<Product>, LEFT]
```

Logical SQL might look like:

```sql
SELECT o.*, l.*, p.*
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN products p ON p.id = l.product_id
WHERE o.id = ?;
```

For a single order:

- If it has 3 lines, the SQL result set has 3 rows repeating the order columns.
- The provider assembles them into one `PurchaseOrder` with an initialized `lines` collection.
- With 0 lines, `LEFT FETCH` preserves the `PurchaseOrder` with an empty collection.

**Fetching collections prevents N+1 at the cost of multiplying SQL rows and columns**, especially for large collections. Match it to the response shape: suitable for a single-order detail view, usually unsuitable for list screens showing hundreds of orders.

## 16. INNER FETCH vs LEFT FETCH

These two choices:

```java
order.fetch("lines", JoinType.INNER);
```

and:

```java
order.fetch("lines", JoinType.LEFT);
```

differ in cardinality.

Using `INNER FETCH` on an empty collection can drop orders having zero lines because no joined child row exists. If the UI must display orders even when `lines` is empty, `LEFT FETCH` is usually appropriate.

For `@ManyToOne(optional = false)` with valid FKs, `INNER FETCH` on `customer` typically will not drop orders. For nullable associations, prefer `LEFT FETCH` to preserve the owner when the relation is null.

**Never choose `INNER` merely assuming it is always faster than `LEFT`:** decide first which entities belong in the result set, then measure query plans.

## 17. Collection FETCH multiplies SQL rows

Suppose three orders exist:

| Order | Line count |
|---|---:|
| O-1 | 2 |
| O-2 | 4 |
| O-3 | 1 |

A `LEFT JOIN FETCH o.lines` can emit:

```text
O-1 + line-A
O-1 + line-B
O-2 + line-C
O-2 + line-D
O-2 + line-E
O-2 + line-F
O-3 + line-G
```

Seven SQL rows for three orders.

Risks:

- Duplicate root entities if the query does not specify distinctness as the provider expects.
- Wasted bandwidth repeating parent order columns.
- Inability to paginate accurately by **order**.
- High memory consumption hydrating large object graphs.
- Fetching a second collection multiplies row counts by the product of collection sizes.

Not every SQL row becomes a separate `PurchaseOrder` instance in the persistence context; JPA maintains identity per entity key. Still, **result list contents and deduplication** must be understood per query and provider.

## 18. `distinct(true)` with collection FETCH

A common query:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

order.fetch("lines", JoinType.LEFT);

cq.select(order).distinct(true);
```

`distinct(true)` in Criteria API corresponds to adding `DISTINCT` at the JPQL level:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

The goal is returning one root entity instance per order when fetching a to-many association.

Points to note:

- `DISTINCT` does not reduce the joined rows read by SQL: the database still sends every line so the provider can hydrate the collection.
- Whether `DISTINCT` is pushed down to SQL or handled in the ORM layer varies by provider and version.
- Hibernate 6 deduplicates entity results for collection fetches automatically in several cases, though relying on provider-specific behavior as a portable rule is unwise.
- Do not confuse `distinct(true)` with `GROUP BY`; distinct does not compute aggregate counts.
- When fetching two large collections, distinct does not cure Cartesian row growth or memory usage.

`distinct(true)` is a **result-set semantics** tool, not a performance silver bullet.

## 19. Why combining collection fetch with pagination easily breaks

Consider:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
order.fetch("lines", JoinType.LEFT);

cq.select(order).distinct(true);
cq.orderBy(cb.desc(order.get("createdAt")));

TypedQuery<PurchaseOrder> query = em.createQuery(cq);
query.setFirstResult(0);
query.setMaxResults(20);

List<PurchaseOrder> page = query.getResultList();
```

Intent: retrieve the 20 newest orders **with all their lines**.

However, SQL joining a to-many produces multiple rows per order. Applying SQL `LIMIT 20` on **SQL rows** could truncate lines of the last order on the page or return fewer than 20 orders. To keep collections intact, providers may fall back to paginating **in memory** after reading the entire result set, which is extremely costly on large datasets.

In Hibernate, pagination alongside a collection fetch can emit warnings, and a setting can turn it into an immediate error instead of silently paginating in RAM:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

Exact property names and configuration vary by Hibernate/Spring Boot version, yet the principle is **catching risky query designs early**.

### Guidelines

- Fetching a **to-one** association does not multiply root rows like a collection, making pagination safer.
- Fetching a **to-many** alongside `setFirstResult`/`setMaxResults` demands caution.
- `DISTINCT` does not ensure accurate, efficient database-level pagination over roots.
- When you need a page of orders with complete lines, prefer a **two-step** strategy or separate fetching.

## 20. Two-step solution for paginated orders with lines

Suppose you need a page of 20 newest `PAID` orders along with all their lines.

**Step A: paginate root IDs without fetching collections.**

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Long> idQuery = cb.createQuery(Long.class);
Root<PurchaseOrder> order = idQuery.from(PurchaseOrder.class);

idQuery.select(order.get("id"))
    .where(cb.equal(order.get("status"), OrderStatus.PAID))
    .orderBy(
        cb.desc(order.get("createdAt")),
        cb.desc(order.get("id"))
    );

List<Long> pageIds = em.createQuery(idQuery)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

**Step B: fetch orders in that page together with lines.**

```java
if (pageIds.isEmpty()) {
    return List.of();
}

CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> pageOrder =
    dataQuery.from(PurchaseOrder.class);

pageOrder.fetch("lines", JoinType.LEFT);

dataQuery.select(pageOrder)
    .distinct(true)
    .where(pageOrder.get("id").in(pageIds));

List<PurchaseOrder> fetched =
    em.createQuery(dataQuery).getResultList();
```

Both snippets belong inside the same handler method knowing `pageIndex` and `pageSize`; do not paste `return List.of()` literally into the middle of code that continues afterward without proper structure.

### Reordering to match the page ID sequence

SQL `IN (:ids)` does not preserve the ordering of `pageIds`. After retrieving `fetched`:

```java
Map<Long, PurchaseOrder> byId = fetched.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> orderedPage = pageIds.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

This snippet requires importing `java.util.*`, `java.util.function.Function`, and `java.util.stream.Collectors`.

How it helps:

1. The first query determines the **exact page of root IDs** and its order.
2. The second query hydrates collections solely for those root IDs.
3. Code restores ordering since `IN` does not preserve sequence.
4. SQL pagination is never applied to a collection-fetch join result.

### Known limitations

- The two queries may observe two slightly different database states under certain isolation levels; if strict snapshot consistency is required, configure transactions/isolation appropriately.
- With large pages, `IN` binds many parameters; observe database limits.
- If Step A's filter uses a to-many join, handle duplicates and ID pagination carefully.
- Use a deterministic sort such as `createdAt DESC, id DESC`, since multiple orders can share `createdAt`.
- On large datasets, consider keyset pagination or batch fetching as appropriate.

## 21. Count queries must stay separate from fetch queries

A paginated view typically needs both:

- `content`: list of orders on the page.
- `totalElements`: total count of matching orders.

Wrong if you take a query that fetches a collection and swap SELECT to COUNT:

```java
Root<PurchaseOrder> order = countQuery.from(
    PurchaseOrder.class
);

order.fetch("lines", JoinType.LEFT);

countQuery.select(cb.count(order)); // Improper.
```

A fetch join defines loading semantics for an owner entity in the query result; a query returning `Long` from `COUNT` does not select the owner entity to attach fetched data. Providers like Hibernate reject this because the owner of the fetched association is absent from the select list.

### Separate count query

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Long> countQuery = cb.createQuery(Long.class);
Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot))
    .where(cb.equal(
        countRoot.get("status"), OrderStatus.PAID
    ));

Long total = em.createQuery(countQuery)
    .getSingleResult();
```

**Never fetch any association solely to count root entities.**

### When a count query needs a to-many JOIN for filtering

Example counting orders containing a line with a given Product SKU:

```java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

Join<OrderLine, Product> product =
    line.join("product", JoinType.INNER);

cq.select(cb.countDistinct(order.get("id")))
  .where(cb.equal(product.get("sku"), sku));
```

Use `countDistinct(order.get("id"))` because multiple lines can duplicate rows for the same order.

Another approach avoiding outer row multiplication is an `EXISTS` subquery. Choose based on clarity, filter shape, and SQL execution plans.

## 22. Filtering by children without an outer to-many JOIN

Example finding orders containing a SKU while returning each root once:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<OrderLine> line = sq.from(OrderLine.class);

Join<OrderLine, Product> product =
    line.join("product", JoinType.INNER);

sq.select(line.get("id"))
  .where(
      cb.equal(line.get("order"), order),
      cb.equal(product.get("sku"), sku)
  );

cq.select(order).where(cb.exists(sq));
```

Business reading: select `PurchaseOrder` if there **exists** an `OrderLine` belonging to that order whose `Product` has the target SKU.

Benefits:

- Does not multiply `PurchaseOrder` rows in the outer query merely to check existence.
- A matching count query can use `cb.count(order)` when no other to-many join exists in the outer query.
- Root pagination by ID/`createdAt` is cleaner to express.

This does not guarantee `EXISTS` is always faster than `JOIN`; databases often transform them similarly. Yet `EXISTS` matches "at least one child" semantics cleanly.

## 23. Deliberately combining subquery filtering with collection fetching

A detail screen needs orders **containing at least one requested Product SKU**, while displaying **all `OrderLine`s of each order**, not merely lines matching the SKU.

You can:

1. Use an `EXISTS` subquery to filter orders.
2. Fetch all `lines` of selected orders once root count is appropriately bounded.

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

order.fetch("lines", JoinType.LEFT);

Subquery<Long> sq = cq.subquery(Long.class);
Root<OrderLine> line = sq.from(OrderLine.class);

Join<OrderLine, Product> product =
    line.join("product", JoinType.INNER);

sq.select(line.get("id")).where(
    cb.equal(line.get("order"), order),
    cb.equal(product.get("sku"), sku)
);

cq.select(order)
  .distinct(true)
  .where(cb.exists(sq));
```

**Why not simply `JOIN o.lines l WHERE l.product.sku = :sku` and treat the collection as fetched?**

An ordinary join does not fetch the collection. Substituting a non-portable filtered fetch join risks hydrating a partial collection containing only matching lines and mistaking it for complete.

Separating filter from fetch makes it clear: SKU decides **whether the order qualifies**, while fetch decides **which order data gets loaded**.

If the outer query can match too many roots, never fetch large collections unboundedly. Combine with two-step pagination as needed.

## 24. Partially filtered collection fetches can corrupt object graph assumptions

Suppose `PurchaseOrder#100` has three lines:

```text
Order#100
├── Line#1: SKU-A
├── Line#2: SKU-B
└── Line#3: SKU-A
```

A search looks for "orders containing SKU-A", yet order details must display **all three** lines.

If the ORM loads a fetched collection containing only Line#1 and Line#3 because of a filter attached to a fetch join, calling:

```java
order.getLines().size()
```

could return 2 instead of 3, falsely suggesting the collection is complete.

Inside a persistence context, the provider also tracks collection state for dirty checking, cascades, and orphan removal. A collection marked initialized yet missing elements can cause dangerous bugs if code later modifies or clears it.

**Never rely on a filtered fetch join over a to-many collection to simulate a "filtered collection" without understanding provider semantics.** For filtered child views, return a dedicated DTO/projection or query `OrderLine` directly:

```java
CriteriaQuery<OrderLine> cq =
    cb.createQuery(OrderLine.class);

Root<OrderLine> line = cq.from(OrderLine.class);
Join<OrderLine, Product> product = line.join("product");

cq.select(line)
  .where(
      cb.equal(line.get("order").get("id"), orderId),
      cb.equal(product.get("sku"), sku)
  );
```

This query returns a **filtered list of line items**, without pretending `PurchaseOrder.lines` is fully initialized.

## 25. DTO projections: JOIN is needed, FETCH usually is not

Suppose a list API only needs:

- Order ID;
- Customer name;
- Order total.

There is no need to hydrate full `PurchaseOrder` and `Customer` entities; return a DTO.

```java
package com.example.dto;

import java.math.BigDecimal;

public record OrderSummary(
    Long orderId,
    String customerName,
    BigDecimal totalAmount
) {}
```

Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderSummary> cq =
    cb.createQuery(OrderSummary.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(cb.construct(
    OrderSummary.class,
    order.get("id"),
    customer.get("displayName"),
    order.get("totalAmount")
));

cq.where(cb.equal(
    order.get("status"), OrderStatus.PAID
));

List<OrderSummary> summaries =
    em.createQuery(cq).getResultList();
```

Equivalent JPQL:

```jpql
SELECT NEW com.example.dto.OrderSummary(
    o.id, c.displayName, o.totalAmount
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :status
```

**Do not add `order.fetch("customer")`**, because the query returns a DTO rather than a `PurchaseOrder` entity requiring association hydration.

In Hibernate, calling fetch join when the owner entity is absent from SELECT throws an error along the lines of "owner of fetched association was not present in select list". That is also why `fetch` does not belong in count queries or scalar projections.

### When projection beats fetching

- List pages displaying only a few columns across multiple entities.
- Stable API responses avoiding accidental direct entity serialization.
- No requirement to mutate returned entities.
- Reducing columns/rows transmitted over JDBC.
- Reading a handful of child fields rather than whole collections.

When mutating a managed aggregate and traversing many associations, entity + fetch plan fits better than a projection. Choose per use case.

## 26. `Tuple` projections with JOIN

Besides constructor expressions, Criteria supports `Tuple`:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

cq.multiselect(
    order.get("id").alias("orderId"),
    customer.get("displayName").alias("customerName")
);

List<Tuple> rows =
    em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    String name = row.get("customerName", String.class);
}
```

Benefit: avoids defining a DTO class for internal-only data. Drawback: string aliases and runtime type lookups are easier to get wrong than strongly typed constructors, and outer layers can couple tightly to query structure.

A `Tuple` holding scalar values does not imply the association was `FETCH`ed into an entity. If downstream code needs full `Customer` entities, plan loading separately.

## 27. Using LEFT JOIN with COUNT for aggregation

Requirement: retrieve each `Customer` and their `PAID` order count, including customers with zero `PAID` orders.

Filtering status in `WHERE` on the right join drops customers lacking `PAID` orders. Use `LEFT JOIN` + `ON`:

```java
public record CustomerPaidCount(
    Long customerId,
    String customerName,
    Long paidOrderCount
) {}
```

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<CustomerPaidCount> cq =
    cb.createQuery(CustomerPaidCount.class);

Root<Customer> customer = cq.from(Customer.class);

Join<Customer, PurchaseOrder> paidOrder =
    customer.join("orders", JoinType.LEFT);

paidOrder.on(
    cb.equal(paidOrder.get("status"), OrderStatus.PAID)
);

cq.select(cb.construct(
    CustomerPaidCount.class,
    customer.get("id"),
    customer.get("displayName"),
    cb.count(paidOrder.get("id"))
));

cq.groupBy(
    customer.get("id"),
    customer.get("displayName")
);
```

Logical SQL:

```sql
SELECT c.id, c.display_name, COUNT(o.id)
FROM customers c
LEFT JOIN purchase_orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID'
GROUP BY c.id, c.display_name;
```

For customers without `PAID` orders, `o.id` is `NULL`, so `COUNT(o.id)` evaluates to `0`.

**Why not `COUNT(*)`?** With `LEFT JOIN`, a customer with no matching orders still produces one SQL row with NULL order columns; `COUNT(*)` returns `1` instead of `0`. Counting `paidOrder.id` counts matched order rows accurately.

## 28. `WHERE`, `ON`, and `GROUP BY` operate at three distinct levels

The Criteria tree distinguishes:

```java
paidOrder.on(onPredicate);
cq.where(wherePredicate);
cq.groupBy(groupExpression);
cq.having(havingPredicate);
```

Each stage has a clear purpose:

| Stage | Action | Example |
|---|---|---|
| `ON` | Controls which right rows match the join | Join only `PAID` orders |
| `WHERE` | Filters rows prior to grouping | Only active customers |
| `GROUP BY` | Groups rows by keys | Group by Customer ID |
| `HAVING` | Filters groups after aggregation | Only customers with at least 2 `PAID` orders |

An example using all stages:

```java
Join<Customer, PurchaseOrder> paidOrder =
    customer.join("orders", JoinType.LEFT);

paidOrder.on(cb.equal(
    paidOrder.get("status"), OrderStatus.PAID
));

cq.where(cb.isTrue(customer.get("active")));

cq.groupBy(
    customer.get("id"),
    customer.get("displayName")
);

cq.having(cb.ge(cb.count(paidOrder.get("id")), 2L));
```

Result: active customers having at least two `PAID` orders. Placing `paidOrder.status = PAID` in `WHERE` eliminates customers with zero `PAID` orders before grouping; that might happen to give the same result for `>= 2`, yet **differs** whenever zero-count groups must remain.

Base query design on data semantics, not just "whatever happens to run".

## 29. Static metamodel: keeping JOIN paths strongly typed

Earlier examples used:

```java
order.join("customer", JoinType.INNER);
```

This is simple, yet `"customer"` is a string: renaming the Java field without updating the query leaves errors hidden until query build or runtime.

The JPA Static Metamodel represents attributes in `_`-suffixed classes generated by an annotation processor, such as:

```java
// Illustrates generated class shape; do not hand-write manually.
@StaticMetamodel(PurchaseOrder.class)
public abstract class PurchaseOrder_ {
    public static volatile SingularAttribute<PurchaseOrder, Customer> customer;
    public static volatile ListAttribute<PurchaseOrder, OrderLine> lines;
    public static volatile SingularAttribute<PurchaseOrder, OrderStatus> status;
}
```

Query:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join(PurchaseOrder_.customer, JoinType.INNER);

cq.select(order).where(cb.equal(
    customer.get(Customer_.region),
    region
));
```

Benefits:

- Better IDE autocomplete and field refactoring.
- Compiler can detect mismatched association types.
- Eliminates mistyped string paths.
- Generic overloads preserve explicit association typing.

Prerequisites: the project needs an annotation processor / metamodel generator compatible with its Jakarta Persistence version and build system. Code will not compile unless `PurchaseOrder_` and `Customer_` are generated.

String-based Criteria is completely valid; static metamodels shine in projects maintaining many Criteria queries long term.

## 30. `Join` on `List`, `Set`, and `Map`

Criteria API distinguishes collection types to expose appropriate operations:

```java
ListJoin<PurchaseOrder, OrderLine> lineJoin =
    order.joinList("lines", JoinType.INNER);
```

Similarly for matching mappings:

```java
SetJoin<Owner, Tag> tagJoin =
    root.joinSet("tags", JoinType.LEFT);

MapJoin<Owner, String, Translation> translationJoin =
    root.joinMap("translations", JoinType.LEFT);
```

The latter two are **syntax templates** requiring real mapped `Owner`, `Tag`, `Translation` entities and `tags`/`translations` fields; they do not belong to the minimal `PurchaseOrder` model in this lesson.

`MapJoin` provides additional APIs:

```java
translationJoin.key();
translationJoin.value();
translationJoin.entry();
```

Depending on need, you can build predicates on keys or values. For example, localized labels:

```java
MapJoin<Product, String, String> label =
    product.joinMap("labels", JoinType.LEFT);

cq.where(cb.equal(label.key(), "vi"));
```

This template assumes `Product.labels` is a `Map<String,String>` mapped via `@ElementCollection`; do not paste it directly into section 1's `Product` class without adding the mapping.

**Do not lump all collection joins together as identical in cardinality.** Across `List`, `Set`, and `Map`, duplicates, ordering, keys, and row counts behave differently; joining to the root still risks multiplying rows by element counts.

## 31. Joining multiple collections can trigger a Cartesian product

Suppose a `PurchaseOrder` has:

- 5 `OrderLine`s;
- 4 shipment events.

If a single query fetches both to-many collections:

```java
order.fetch("lines", JoinType.LEFT);
order.fetch("shipments", JoinType.LEFT);
```

then the SQL result set **can produce 5 × 4 = 20 rows for that single order**, before even counting other associations. Here `shipments` is a hypothetical collection added to the model.

If a query fetches 100 orders of similar average size, transmitted and processed row volumes surge sharply.

### Hibernate and `MultipleBagFetchException`

In Hibernate, attempting to fetch multiple bag collections in one query can trigger `MultipleBagFetchException`. This is a Hibernate-specific limitation/guard, not a JPA-mandated exception across all providers.

**Do not blindly convert every `List` to a `Set` just to silence the error** when domain semantics disagree. Changing collection types affects equality, ordering, and mappings; SQL Cartesian row explosion still occurs even when the provider permits the query.

Strategies worth considering:

- Fetch one collection in the main query and load others via batch fetching or separate queries.
- Split queries by aggregate or collection when needed.
- Project a DTO with only the fields needed on screen.
- Bound root IDs before fetching to-many collections.
- Measure SQL row count, memory usage, and response size.

## 32. To-one fetching typically causes less row multiplication than to-many fetching

For example, a `PurchaseOrder` has:

- exactly one `Customer`;
- each `OrderLine` has exactly one `Product`.

Fetching `Customer` from `order`:

```java
order.fetch("customer", JoinType.INNER);
```

does not multiply `PurchaseOrder` rows by **Customer count**, because each order references a single customer.

Whereas fetching `lines`:

```java
order.fetch("lines", JoinType.LEFT);
```

expands the result set by **`OrderLine` count**.

Even so, a query with many to-one fetches still loads many columns, joins, and unneeded data. With nullable or deep relationships, SQL plans can also grow complex.

**The rule is not merely "always fetch to-one, never fetch to-many"**. More accurately:

- To-one fetches generally suit screens needing a few associations.
- To-many fetches suit small root counts where the full collection is genuinely required.
- For large root lists, DTOs or batched/secondary queries generally outperform wide fetch graphs.

## 33. `EntityGraph` as an option for decoupling fetch plans from filters

Criteria API can use `Join` for filtering alongside **JPA `EntityGraph`** to declare what data to load.

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(order).where(
    cb.equal(customer.get("region"), region)
);

EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

TypedQuery<PurchaseOrder> query = em.createQuery(cq);

query.setHint("jakarta.persistence.fetchgraph", graph);

List<PurchaseOrder> result = query.getResultList();
```

Here:

- Criteria `join` builds the `region` filter predicate.
- `EntityGraph` requests loading `customer` via the fetch graph.
- No cast from `Fetch` to `Join` is needed.
- The provider chooses the actual loading plan per the `EntityGraph` contract; **`EntityGraph` does not guarantee every association is fetched in one SQL JOIN**.

Two standard hints exist:

| Hint | General meaning |
|---|---|
| `jakarta.persistence.fetchgraph` | Uses the graph to identify attributes to eagerly fetch under fetch-graph semantics; unlisted attributes behave according to spec/provider rules |
| `jakarta.persistence.loadgraph` | Attributes in the graph are eagerly fetched; unlisted attributes follow mapping fetch defaults |

Understand the differences between graph semantics and provider behavior, especially around `EAGER`-mapped associations. If portability across JPA providers matters, verify loading outcomes against your Jakarta Persistence version's specification.

## 34. Multi-level EntityGraphs

To load `PurchaseOrder.lines` and `OrderLine.product` using `EntityGraph`:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<OrderLine> lines =
    graph.addSubgraph("lines");

lines.addAttributeNodes("product");
```

Then attach the hint:

```java
TypedQuery<PurchaseOrder> query = em.createQuery(cq);
query.setHint("jakarta.persistence.fetchgraph", graph);
```

`EntityGraph` and `root.fetch(...).fetch(...)` share the goal of declaring **which associations to load**, though their specification mechanics and resulting SQL plans can differ. With large to-many graphs, row multiplication and memory risks remain even when the query code looks compact.

### When to use EntityGraph

- Multiple screens share the same filter predicates but need different association subsets.
- You want to decouple the fetch plan from the predicate tree.
- Using Spring Data JPA repositories with `@EntityGraph`.
- Avoiding implementation-specific casts on `Fetch`.
- Reusing a graph across compatible entity queries.

### When to use `fetch()` directly

- An entity query serves one specific, fixed fetch plan.
- You want fetch paths immediately visible in the same Criteria block.
- The query is neither a count/DTO projection nor misusing pagination.

Neither option always wins; aim for **readable query trees and properly scoped data loading**.

## 35. `FetchType.LAZY/EAGER` and query fetches do not replace each other

The mapping:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

defines the default strategy when a query specifies no custom fetch plan.

Per query, calling:

```java
root.fetch("customer", JoinType.LEFT);
```

requests loading that association immediately for returned roots.

Never switch a mapping to `EAGER` just because one screen occasionally displays `Customer`:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

`EAGER` can affect **every query** returning `PurchaseOrder`, even use cases needing only `orderCode`. Some providers satisfy `EAGER` using secondary SELECTs when queries lack `JOIN FETCH`, causing unexpected N+1 queries.

Conversely, `LAZY` mappings prevent blindly calling `getCustomer().getName()` outside the persistence context if `Customer` was never initialized. Queries, fetch graphs, or DTOs must align at the service boundary.

### A common strategy

- Map associations `LAZY` whenever domain rules allow.
- Query entities with explicit fetch plans only for use cases needing the graph.
- Use DTO projections for list screens and reports.
- Never serialize arbitrary entity graphs to JSON blindly.
- Inspect SQL when use cases touch high row counts.

## 36. Managed state and N+1 risk

An `EntityManager` maintains a persistence context tracking managed entities.

Without fetching:

```java
List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
```

If `LAZY` `customer` is unloaded, the provider can issue additional SELECTs to retrieve `Customer`. If multiple orders share a `Customer`, the first-level cache can reuse the loaded entity so SELECT count does not strictly equal order count, yet it can still trigger **N+1 SELECTs across distinct accessed association keys**.

Mitigations:

1. Fetch to-one associations in the query when genuinely needed.
2. Use a DTO projection over a `JOIN`.
3. Apply batch fetching or an appropriate `EntityGraph`.
4. Load needed `Customer` entities in batch within the transaction.
5. Do not traverse associations if the API does not need their fields.

Adding `Join<PurchaseOrder,Customer>` for filtering does not by itself solve this scenario.

## 37. Criteria `JOIN` vs `FETCH` in DTO results and managed entities

Two common result shapes:

**Entity result:**

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

order.fetch("customer", JoinType.LEFT);

cq.select(order);
```

Outcome: managed `PurchaseOrder` objects with the requested fetch plan.

**DTO result:**

```java
CriteriaQuery<OrderSummary> cq =
    cb.createQuery(OrderSummary.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);

cq.select(cb.construct(
    OrderSummary.class,
    order.get("id"),
    customer.get("displayName"),
    order.get("totalAmount")
));
```

Outcome: DTO holding only requested values, with no need for Hibernate to hydrate associations on owner entities.

DTOs are not dirty-checked by the persistence context like entities. If the goal is updating the database in the same transaction, load appropriate managed entities; if the goal is read-only display, DTOs are typically leaner and clearer.

## 38. Alias scoping in Criteria Queries

When multiple joins exist, name variables after their roles:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customerForFilter =
    order.join("customer", JoinType.INNER);

Join<PurchaseOrder, OrderLine> linesForSku =
    order.join("lines", JoinType.INNER);

Join<OrderLine, Product> productForSku =
    linesForSku.join("product", JoinType.INNER);
```

In Java code, variables organize tree nodes. You can also attach `alias(...)` to selections/from nodes as needed:

```java
order.alias("o");
customerForFilter.alias("c");
productForSku.alias("p");
```

Never use aliases to mask two joins with different semantics. For example, `customerForFilter` and a separate `customerForDisplay` created by two `join` calls can remain two distinct `JOIN` nodes; giving them matching aliases does not automatically merge them in every provider.

### Reusing Join nodes

If the same `Customer` join serves both `region` and `displayName`, reuse the **same reference**:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

Predicate byRegion =
    cb.equal(customer.get("region"), region);

Order byName =
    cb.asc(customer.get("displayName"));
```

Avoid calling `order.join("customer")` again in every spot just to save a variable. Providers may emit extra joins, making SQL noisy or changing results when `ON` conditions exist.

## 39. Reusing Joins in dynamic queries

Suppose filters include:

- `Customer.region`;
- `PurchaseOrder.status`;
- `Product.sku` if provided by the user.

Create joins conditionally when needed:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

List<Predicate> predicates = new ArrayList<>();

if (status != null) {
    predicates.add(cb.equal(
        order.get("status"), status
    ));
}

if (region != null && !region.isBlank()) {
    Join<PurchaseOrder, Customer> customer =
        order.join("customer", JoinType.INNER);

    predicates.add(cb.equal(
        customer.get("region"), region
    ));
}

if (sku != null && !sku.isBlank()) {
    Join<PurchaseOrder, OrderLine> line =
        order.join("lines", JoinType.INNER);

    Join<OrderLine, Product> product =
        line.join("product", JoinType.INNER);

    predicates.add(cb.equal(
        product.get("sku"), sku
    ));
}

cq.select(order)
  .distinct(true)
  .where(predicates.toArray(new Predicate[0]));

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
```

This template uses `status` of type `OrderStatus` and validated `region`/`sku` `String`s passed into the service. `ArrayList` must be imported from `java.util`.

Benefits:

- Skips joining `Customer` when no customer filter applies.
- Skips joining `lines`/`product` when no SKU filter applies.
- Avoids long `:param IS NULL OR ...` predicates that impede optimization.
- Makes it clear which query tree branches appear for each active filter.

Caveat: when applying multiple conditions on the same collection, verify whether they target **the same child element or different child elements**, rather than carelessly spawning multiple joins.

## 40. Two predicates on the same collection: same element or two different elements?

Suppose you want "orders containing an SKU-A line with quantity >= 2".

Correct when both conditions apply to **the same `OrderLine`**:

```java
Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

Join<OrderLine, Product> product =
    line.join("product", JoinType.INNER);

cq.where(
    cb.equal(product.get("sku"), "SKU-A"),
    cb.ge(line.get("quantity"), 2)
);
```

If code creates **two separate joins** to `lines`:

```java
Join<PurchaseOrder, OrderLine> lineForSku =
    order.join("lines", JoinType.INNER);

Join<PurchaseOrder, OrderLine> lineForQuantity =
    order.join("lines", JoinType.INNER);
```

and applies:

```java
Predicate skuMatch = ...;     // On lineForSku.
Predicate quantityMatch = ...; // On lineForQuantity.
```

then the query means: one line has SKU-A **and another (possibly different) line** has quantity >= 2. It does not ensure the same line satisfies both conditions.

This is a **logical design flaw**, not merely a performance issue.

### When two distinct elements are genuinely required

For example, "orders having an SKU-A line and an SKU-B line", two separate joins or two `EXISTS` subqueries fit. In that case you deliberately choose "exists A" **and** "exists B", rather than impossibly requiring one `OrderLine` to hold both SKU-A and SKU-B.

## 41. Choosing `EXISTS` when collection checks only test existence

Instead of a to-many join inflating outer query cardinality, "at least one SKU-A line with quantity >= 2" can use a correlated subquery:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Long> sq = cq.subquery(Long.class);

Root<OrderLine> line = sq.from(OrderLine.class);

Join<OrderLine, Product> product =
    line.join("product", JoinType.INNER);

sq.select(line.get("id")).where(
    cb.equal(line.get("order"), order),
    cb.equal(product.get("sku"), "SKU-A"),
    cb.ge(line.get("quantity"), 2)
);

cq.select(order).where(cb.exists(sq));
```

Advantages:

- Both SKU and quantity conditions target the single `line` alias.
- Outer results are not multiplied across lines.
- Root sorting and pagination stay straightforward.
- A separate count query can mirror the same `EXISTS` check.

An `EXISTS` query can still be costly without appropriate indexes or selective predicates; inspect execution plans to tune.

## 42. Criteria `JOIN` rules do not replace owning-side rules

Criteria Joins follow association mappings:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

and:

```java
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

Joining from `PurchaseOrder` to `lines`:

```java
order.join("lines");
```

does not turn the `@OneToMany(mappedBy)` side into the **owning side** of the FK. Owning side governs **persisting relationships**, whereas Criteria Join governs **reading/filtering results**.

Therefore:

- Queries can join across the inverse side normally.
- When persisting/updating an `OrderLine`, you still must set `OrderLine.order` to write the FK.
- `fetch("lines")` does not give code license to mutate managed collections arbitrarily.
- Cascade and `orphanRemoval` belong to mapping lifecycle semantics, unaffected by Criteria `JoinType`.

Do not confuse query tree design with object-graph mutation design.

## 43. INNER JOIN and `WHERE` over nullable associations

Suppose a variant of `PurchaseOrder` contains:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "sales_agent_id")
private SalesAgent salesAgent;
```

and `salesAgent` is nullable.

If a query writes:

```java
Join<PurchaseOrder, SalesAgent> agent =
    order.join("salesAgent", JoinType.INNER);
```

every order lacking a sales agent is eliminated, **even without adding any predicate** on `agent`.

To keep all orders while displaying agent names when present:

```java
Join<PurchaseOrder, SalesAgent> agent =
    order.join("salesAgent", JoinType.LEFT);
```

and use a DTO projection where `agent.get("name")` returns null for orders without an agent.

This snippet illustrates a hypothetical association absent from the base `PurchaseOrder`; you must define the `SalesAgent` entity and mapping before compiling.

### Default joins can silently alter results

If a dynamic query framework unconditionally adds `order.join("salesAgent")` even when the agent filter is null, results quietly lose orders lacking agents. That is why joins must be created **deliberately**, never just "to keep paths handy".

## 44. Multi-level fetch over nullable associations

If `OrderLine.product` were nullable in another domain, the chain:

```java
Fetch<PurchaseOrder, OrderLine> lineFetch =
    order.fetch("lines", JoinType.LEFT);

lineFetch.fetch("product", JoinType.INNER);
```

could drop lines lacking a `Product` in the underlying SQL join structure. Once a parent branch uses `LEFT`, following it with `INNER` requires careful thought about nested joins and missing-row semantics.

If the goal is keeping the `Order` and every `Line` even when `Product` is absent, consider:

```java
Fetch<PurchaseOrder, OrderLine> lineFetch =
    order.fetch("lines", JoinType.LEFT);

lineFetch.fetch("product", JoinType.LEFT);
```

In our base model, `product_id` is non-null with a valid FK, so nullable `Product` is an illustrative extension. Key point: **`JoinType` at every level of a fetch graph affects which rows survive**.

## 45. Errors reading data outside a transaction

Suppose a service queries orders without fetching `Customer` or `Lines`:

```java
List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

After the persistence context closes, a controller or JSON serializer calls:

```java
orders.get(0).getLines().size();
```

Because `lines` is `LAZY` and uninitialized, Hibernate can throw `LazyInitializationException`. This Hibernate-specific failure arises from attempting lazy loading when no active session remains.

The fix is neither flipping every association to `EAGER` nor keeping database transactions open indiscriminately throughout the entire HTTP response.

Better choices:

- Map to a DTO inside the service.
- Choose the right fetch plan for the response.
- Issue a dedicated query loading needed collections by IDs.
- Align transaction boundaries with the use case.
- Never serialize raw unmanaged/uncontrolled entity graphs.

**Fetching is a read use-case design decision**, not a switch to "make every getter work everywhere".

## 46. `JOIN FETCH` and object graph cycles during serialization

Consider bidirectional navigation:

```text
PurchaseOrder.lines → OrderLine.order → PurchaseOrder.lines → ...
```

Fetching `lines` does not stop a serializer from walking back through `line.order` and descending into `lines` again. Returning entities directly from an API risks:

- infinite serialization recursion;
- leaking internal fields;
- triggering additional lazy loads;
- bloating response payloads;
- causing unforeseen N+1 queries.

Usually you want dedicated DTOs:

```java
public record OrderLineView(
    Long lineId,
    String sku,
    int quantity
) {}

public record OrderDetailView(
    Long orderId,
    String customerName,
    List<OrderLineView> lines
) {}
```

You can load the appropriate entity graph in the service and map to DTOs, or project DTOs directly depending on requirements. Fetch graphs are an **entity-reading mechanism**, not an API contract.

## 47. When should `JOIN FETCH` NOT appear?

Cases requiring caution:

| Case | Why? | Alternative |
|---|---|---|
| `COUNT` queries | Owner entity is not selected for fetching | Separate count query without fetch |
| DTO/scalar projections | No owner graph to hydrate; providers may reject it | Ordinary `JOIN` + `construct`/`Tuple` |
| Pagination over to-many | SQL multiplies rows; provider may paginate in RAM | Two-step IDs then fetch/batch |
| Two or more large collections | Cartesian row explosion, possible multiple bag fetch error | Split queries, batch/subselect |
| Checking child existence only | Fetching entire collection wastes I/O | `EXISTS` or ordinary `JOIN` |
| Needing only a few related columns | Fetching full target entities loads extra columns | DTO projection |
| Streaming many root rows | Hydrating wide graphs consumes heavy memory | Projection or batching |
| Filtering collection to only matching subset | Risk of partially populated managed collection | Separate child query or DTO |
| Dynamic filters with many optional joins | Extra joins and hard-to-control cardinality | Add joins only when actually needed |

A query with fewer lines of Java packed with fetches is not inherently simpler or faster than well-bounded smaller queries.

## 48. Should you use `RIGHT JOIN` in Criteria?

JPA `JoinType` includes `INNER`, `LEFT`, and `RIGHT`. However, provider and dialect support for `RIGHT OUTER JOIN` varies; several JPA references consider `RIGHT JOIN` non-portable.

If you need to "keep all right-side entities", you can usually **flip the query root**:

Instead of:

```text
FROM Customer c RIGHT JOIN c.orders o
```

consider:

```text
FROM PurchaseOrder o LEFT JOIN o.customer c
```

when mappings and semantics permit.

Which entity sits as the Criteria root determines:

- the returned entity type;
- outer result cardinality;
- pagination strategy;
- how joins and fetches are structured;
- `NULL` checking semantics.

Choose the **root matching your primary result type**. Do not force an unnatural root and patch it with `RIGHT JOIN` merely out of SQL habit.

## 49. Multiple Roots vs Association Joins

Criteria permits:

```java
Root<Customer> customer = cq.from(Customer.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
```

This creates **two roots in FROM**, effectively forming a Cartesian product / cross join unless linked by predicates.

Adding a condition:

```java
cq.where(cb.equal(
    order.get("customer"), customer
));
```

simulates a link, yet is unnecessary when a mapped association already exists.

Since `PurchaseOrder.customer` exists, the cleaner expression is:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer");
```

### When are multiple Roots reasonable?

They fit entities lacking a direct mapped association that must be related by some business rule, keeping cross-product cardinality firmly under control. In portable JPA Criteria, navigating mapped associations via `join` is the natural path when mappings exist.

Never treat `cq.from(Customer.class)` as a "new join" equivalent to `order.join("customer")`. Their FROM trees and outer-join semantics differ.

## 50. JPQL `JOIN ON`, Criteria `Join.on()`, and provider extensions

In JPA Criteria, `on(Predicate...)` attaches to a `Join` node created over an association:

```java
Join<Customer, PurchaseOrder> orderJoin =
    customer.join("orders", JoinType.LEFT);

orderJoin.on(
    cb.equal(orderJoin.get("status"), OrderStatus.PAID)
);
```

Do not infer from SQL `JOIN arbitrary_table ON ...` that every JPA provider supports `Join<EntityA, EntityB>` between two entities without a mapped association.

Certain Hibernate HQL/Criteria extensions support ad-hoc entity joins or derived joins, yet those are not guaranteed portable standard JPA Criteria.

If you must join two unmapped entities:

- Evaluate whether the domain mapping should model the relationship.
- Consider multiple roots with tight predicates while controlling cardinality.
- Use subqueries or native SQL for complex arbitrary table joins.
- Avoid provider extensions if cross-provider portability is a goal.

## 51. Query trees and multi-tenant data isolation

In multi-tenant systems, queries joining associations must still preserve tenant boundaries. For example, if both `PurchaseOrder` and `Customer` carry `tenantId`:

```java
Predicate orderTenant = cb.equal(
    order.get("tenantId"), currentTenantId
);

Predicate customerTenant = cb.equal(
    customer.get("tenantId"), currentTenantId
);

cq.where(orderTenant, customerTenant);
```

This is an **extended example**: the initial model omitted `tenantId`; add the field mapping before compiling.

Follow these rules:

- `currentTenantId` must come from a trusted authentication context.
- Never accept a client-submitted tenant ID as authorization proof.
- A `JOIN` does not automatically restrict data to the active tenant if query/model constraints are missing.
- `EntityGraph` and `fetch` do not replace security predicates.
- Enforce scoping across outer queries, subqueries, and association targets so cross-tenant reads cannot slip through.

Query design must guarantee **the exact authorized dataset** before tuning execution speed.

## 52. Execution and SQL may differ from the Java tree shape

A Criteria query:

```java
Join<PurchaseOrder, Customer> c =
    order.join("customer");

order.fetch("lines", JoinType.LEFT);
```

does not force SQL to emit literally two JOINs in the exact Java call sequence. The provider may:

- assign aliases and reorder joins;
- add joins to satisfy `EAGER` mappings;
- collapse or reuse equivalent joins;
- issue secondary SELECTs for certain fetch-graph strategies;
- emit dialect-specific SQL syntax;
- push `DISTINCT` into SQL or deduplicate entity instances in the ORM layer;
- reorder loads to hydrate collections.

Developers should separate three layers:

**Criteria tree**: expresses semantic intent of the query.

**Generated SQL**: how the provider translates that intent for the database.

**Execution plan**: how the database executes index scans, join algorithms, grouping, and sorting.

When a query is slow or returns unexpected results, inspect all three layers.

## 53. Logging SQL to observe Joins and Fetches

In Spring Boot with Hibernate 6, development logging can be enabled via:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Be careful: bind logs can expose sensitive data such as emails, customer IDs, tokens, or financial amounts. Never enable unrestricted bind logging in production.

When inspecting SQL output, check:

1. How many JOINs actually appear in SQL?
2. Are they `INNER` or `LEFT`, and do conditions sit in `ON` or `WHERE`?
3. Are multiple SQL rows repeating the same root ID?
4. Are associated entity columns selected for hydration?
5. After the query returns, does reading `Customer`/`Lines` trigger extra SELECTs?
6. Are there signs of N+1 queries?
7. Are collection-fetch pagination warnings appearing?
8. Do `DISTINCT`, `ORDER BY`, and `LIMIT`/`OFFSET` match expectations in SQL?
9. When fetching multiple collections, by what factor does row count grow?
10. Does the `COUNT` query contain unnecessary fetches or extra joins?

**Do not look at a single SQL `JOIN` and conclude "it's eagerly loaded".** Inspect returned entities, subsequent SQL statements, and provider behavior.

## 54. Choosing indexes for Join and Filter conditions

Example query criteria:

```jpql
SELECT o FROM PurchaseOrder o
JOIN o.customer c
WHERE c.region = :region
  AND o.status = :status
ORDER BY o.createdAt DESC
```

Candidate indexes depending on database, row counts, and selectivity:

```sql
CREATE INDEX idx_customers_region
    ON customers(region);

CREATE INDEX idx_purchase_orders_customer
    ON purchase_orders(customer_id);

CREATE INDEX idx_purchase_orders_status_created
    ON purchase_orders(status, created_at);
```

For SKU filtering via `OrderLine`:

```sql
CREATE INDEX idx_products_sku
    ON products(sku);

CREATE INDEX idx_order_lines_product_order
    ON order_lines(product_id, order_id);
```

These are **candidate examples**, not a mandate that every system create all of them. Some may already exist from `UNIQUE`/`PRIMARY KEY` constraints, and databases choose plans differently. Indexes carry storage and write costs; verify with `EXPLAIN` and runtime metrics on representative datasets.

A query fetching a huge to-many collection will not magically become lightweight merely by adding indexes; the row volume transferred and hydrated can still be immense.

## 55. Workflow for designing a Criteria Query with Join/Fetch

When implementing a new requirement, follow this sequence:

**Step 1: Choose the result type.** Returning managed entities, DTOs, `Tuple`s, or an aggregate count? Result type determines whether fetching makes sense.

**Step 2: Choose the Root.** Which entity is the unit appearing once per result or paginated item? For an orders page, the root is `PurchaseOrder`.

**Step 3: List association-dependent filters.** Customer region requires joining `Customer`; SKU requires joining `OrderLine` → `Product` or using `EXISTS`.

**Step 4: Pick JoinType.** Can the association be absent? Must the owner survive when missing? `INNER` or `LEFT`?

**Step 5: Place predicates carefully.** With `LEFT JOIN`, putting association predicates in `ON` vs `WHERE` changes semantics.

**Step 6: Check cardinality.** Does a to-many join multiply root rows? Do you need `DISTINCT`, `EXISTS`, or `COUNT DISTINCT`?

**Step 7: Design the fetch plan.** Will code read `Customer`, `Lines`, or `Product` afterward? Fetch only needed associations.

**Step 8: Verify pagination.** When fetching collections, avoid paginating directly over join rows; consider paging IDs first, then fetching.

**Step 9: Build an independent count query.** Keep only joins and predicates required to count; never copy the content query's fetch graph into count.

**Step 10: Inspect SQL and real data.** Check query results, duplicate roots, N+1 queries, row counts, and execution plans.

Summary diagram:

```mermaid
flowchart TD
    A[Choose result: entity / DTO / count] --> B[Choose Root]
    B --> C[Join graph for filters and projections]
    C --> D{Nullable association?}
    D -->|Yes| E[LEFT JOIN and weigh ON vs WHERE]
    D -->|No| F[INNER JOIN when appropriate]
    E --> G[Check to-many joins and duplicates]
    F --> G
    G --> H{Load associations onto entity?}
    H -->|Yes| I[Fetch graph / EntityGraph]
    H -->|No| J[Keep ordinary Join]
    I --> K{Collection fetch + pagination?}
    K -->|Yes| L[Page IDs first, then fetch separately]
    K -->|No| M[Standard query]
    J --> M
    L --> N[Independent COUNT query]
    M --> N
    N --> O[Inspect SQL, N+1, memory, and results]
```

## 56. Common issues and fixes

| Symptom | Cause | Fix |
|---|---|---|
| Has `join("customer")` yet still triggers N+1 reading `Customer` | Ordinary join does not force association fetching | Use `fetch`, `EntityGraph`, or DTO |
| Cannot call `get("region")` on `Fetch` | `Fetch` is not a `Path` in portable API | Use `Join` for predicates |
| Casting `Fetch` to `Join` works on one provider, fails elsewhere | Relies on implementation detail | Never cast; separate filter join from fetch |
| `LEFT JOIN` drops Customers without orders | Right-side predicate sits in `WHERE` | Use `Join.on` or `NOT EXISTS` per business rules |
| Same order appears multiple times | To-many join multiplies rows | `distinct(true)`, `EXISTS`, or restructure query |
| Count exceeds true root count | Counting rows after a to-many join | `countDistinct(root.id)` or `EXISTS` |
| Count query fails complaining fetch owner is not selected | Reusing `fetch` in a `Long` count query | Build a dedicated count query with no fetch |
| Page of 20 orders returns fewer than 20 or runs slowly | Collection fetch + pagination | Paginate IDs first, then fetch associations |
| Query returns hundreds of thousands of rows | Fetching multiple collections creates row product | Split queries, batch, or use DTOs |
| Hibernate throws `MultipleBagFetchException` | Fetching multiple bag collections | Separate fetches; do not mechanically swap `List` to `Set` |
| SQL has JOIN yet association stays lazy | Join is for filtering, not state hydration | Define a fetch plan for the use case |
| Using `fetch` in a DTO projection throws an error | Owner entity missing from select list | Ordinary join + DTO constructor |
| SKU filter restricts `lines` collection to matching rows only | Attempting to filter a to-many fetch | Filter root via `EXISTS`, load full collection separately |
| Dynamic query emits duplicate JOINs | Calling `join` repeatedly instead of reusing node | Keep `Join` reference by path and semantics |
| Two conditions placed on two separate `Join("lines")` | No longer enforcing same child element | Share one `Join` or use `EXISTS` |
| `join("product")` fails saying field does not exist | Wrong association level | Join from `OrderLine` to `Product` |
| `RIGHT JOIN` fails across providers | `RIGHT` support is not portable | Flip `Root` and use `LEFT JOIN` |
| Extra `Root` in FROM explodes row counts | Unintended Cartesian product | Use mapped association `Join` |
| Deep fetch spikes memory | Loading wider graph than needed | Lean DTO/fetch, inspect SQL |
| Returning entity from API hits recursion/lazy errors | Serializing object graph instead of DTO | Return DTOs, load data inside service |
| `EntityGraph` does not emit a single SQL JOIN as assumed | Graph declares fetch plan, not guaranteed single SQL | Inspect SQL and provider strategy |
| `INNER` fetch on empty collection drops root | `INNER JOIN` excludes parents with zero children | Use `LEFT` fetch if root must remain |
| Count over `LEFT JOIN` with zero orders returns 1 | Using `COUNT(*)` | Use `COUNT(order.id)` |
| Switching mapping to `EAGER` slows all queries | Mapping-level fetch applies globally | Keep `LAZY` and declare per-use-case fetch plans |

## 57. Practice exercises

### Exercise 1: find orders for Customers in HCM region

Requirement is filtering only, without displaying Customer details:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(order).where(
    cb.equal(customer.get("region"), "HCM")
);
```

**Explanation:** an ordinary `JOIN` suffices when `Customer` state is not needed after the query.

### Exercise 2: find HCM orders and display Customer name

You can add:

```java
order.fetch("customer", JoinType.INNER);
```

or choose a DTO projection selecting `customer.displayName`. For list screens needing few columns, DTOs typically reduce loaded fields.

### Exercise 3: get Customers without PAID orders

Use `LEFT JOIN` + `ON` + `IS NULL`:

```java
Join<Customer, PurchaseOrder> paid =
    customer.join("orders", JoinType.LEFT);

paid.on(cb.equal(
    paid.get("status"), OrderStatus.PAID
));

cq.where(cb.isNull(paid.get("id")));
```

Or use `NOT EXISTS`. Do not move the `PAID` predicate into `WHERE` if the intent is preserving customers lacking `PAID` orders.

### Exercise 4: return a page of 50 orders with lines

Do not directly run:

```java
root.fetch("lines", JoinType.LEFT);
em.createQuery(cq).setMaxResults(50);
```

**Explanation:** collection fetching may cause in-memory pagination or miss root page expectations. Query the page of IDs first, then fetch lines for those selected IDs.

### Exercise 5: count orders containing SKU-A

Do not directly count rows after a to-many `JOIN`. Use `countDistinct(order.id)` or `EXISTS` to count "orders" rather than "lines".

### Exercise 6: API only needs `orderId`, `customerName`, `totalAmount`

Use `Join` and `cb.construct(OrderSummary.class, ...)`. Do not fetch full `Order` and `Customer` graphs just to read three values.

### Exercise 7: orders with an SKU-A line of quantity >= 2

Use the **same `Join<OrderLine>`** for both SKU and quantity, or a correlated `EXISTS` with one `line` alias. Never create two separate joins that accidentally allow two different lines to satisfy half of the condition each.

### Exercise 8: open Order Detail with Lines and Product

Use nested fetches in a query loading one root by ID:

```java
Fetch<PurchaseOrder, OrderLine> lines =
    order.fetch("lines", JoinType.LEFT);

lines.fetch("product", JoinType.LEFT);
```

Then map results to a DTO. For multi-order lists, use a leaner strategy to avoid large payloads.

## 58. Summary

In Criteria API, **Join** and **Fetch** are two branches of query design answering two distinct questions:

```text
JOIN  → which data links does the query need to filter/project/sort?
FETCH → which associations must be loaded onto returned entities?
```

Practical checklist:

1. Create `CriteriaQuery<T>` with `Root<T>` matching the primary result entity.
2. Use `join(...)` to construct paths to associations required for predicates or projections.
3. Choose `INNER`/`LEFT` and place predicates in `ON` or `WHERE` deliberately.
4. When joining to-many, check for root row multiplication; apply `distinct(true)`, `countDistinct`, or `EXISTS` per exact semantics.
5. Use `fetch(...)` or `EntityGraph` to load genuinely needed associations; never cast `Fetch` to `Join` for filtering.
6. With collection fetches, watch SQL row counts, multiple bag fetches, N+1, and especially pagination.
7. Separate **content queries**, **count queries**, and **DTO projections** by purpose rather than overloading one Criteria tree.
8. Inspect actual SQL, indexes, latency, and hydrated data volume before optimizing.

**Designing Join and Fetch in the query tree** is not merely memorizing two methods (`join()` and `fetch()`); it is accurately separating **the target result set** from **the related data to hydrate**, ensuring Criteria API queries are business-accurate, maintainable, and free of unexpected database overhead.
