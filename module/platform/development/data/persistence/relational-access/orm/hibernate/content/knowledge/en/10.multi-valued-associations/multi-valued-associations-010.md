# Bounding Object Graphs and Avoiding Unnecessary Full-Collection Loads in Hibernate

In applications using Hibernate, an entity often links to many other entities. When an association has **one-to-many** (`@OneToMany`), **many-to-many** (`@ManyToMany`), or value-collection (`@ElementCollection`) cardinality, a seemingly simple operation can pull in thousands or even millions of elements if the application does not actively bound the data to load.

For example, a customer list screen only needs names and order counts. Loading `Customer` together with all `orders`, and then for each `Order` loading `lines` and `products`, makes the application fetch an object graph far larger than the information the screen actually uses.

The goal of this lesson is to know how to **define object-graph boundaries** for each use case, distinguish unloaded collections from loaded ones, and choose appropriate queries, pagination, projections, or fetch strategies. You must reduce unnecessary queries **and** bound SQL row counts, materialized object counts, connection hold times, and memory usage.

## 1. How can an object graph blow up?

Suppose a sales domain has these associations:

```mermaid
flowchart LR
    C["Customer"] -->|"1 → N"| O["PurchaseOrder"]
    O -->|"1 → N"| L["OrderLine"]
    L -->|"N → 1"| P["Product"]
    C -->|"1 → N"| A["Address"]
    P -->|"N ↔ N"| T["Tag"]
```

If a customer averages 80 orders, each order has 12 lines, and each product has 5 tags, traversing every link can touch:

| Level | Illustrative element count |
|---|---:|
| Root customer | 1 |
| Orders | 80 |
| Order lines | 80 × 12 = 960 |
| Hops from order line to product | Up to 960; duplicate products may be shared in the persistence context |
| Hops from product to tag | Up to 960 × 5 = 4,800 before accounting for overlap |

These numbers only illustrate **the number of elements or association hops traversable**, not fixed SQL counts. Hibernate uses a first-level cache, batching, lazy loading, and other load mechanisms, so actual query counts depend on mapping and usage.

The core issue: a tiny root entity **places no bound on the size of the reachable graph**.

### 1.1. Three forms of cost to distinguish

- **Query count:** lazy-loading loops can trigger `N+1` SQL statements.
- **Row count and transferred data:** a large `JOIN FETCH` can produce huge numbers of SQL rows repeating root columns.
- **In-memory object count:** Hibernate has to instantiate or retrieve entities/collections and track them in the persistence context, consuming memory and CPU.

Optimizing one dimension can worsen another. For example, replacing 101 queries with one giant join query is not necessarily faster if the new query returns hundreds of thousands of rows.

## 2. Setting up the illustrative model

Consider the tables:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customer(id),
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(30) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_order(id),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL
);
```

Condensed Jakarta Persistence mappings:

```java
import jakarta.persistence.*;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public List<PurchaseOrder> getOrders() { return orders; }
}

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Column(name = "status", nullable = false)
    private String status;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public String getStatus() { return status; }
    public List<OrderLine> getLines() { return lines; }
}

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_id", nullable = false)
    private Long productId;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public Long getProductId() { return productId; }
    public int getQuantity() { return quantity; }
}
```

In this model:

- `Customer.orders` and `PurchaseOrder.lines` are two collections; both are set to `LAZY`.
- `PurchaseOrder.customer` and `OrderLine.order` are single-valued references; the example also explicitly chooses `LAZY`.
- `mappedBy = "customer"` and `mappedBy = "order"` point to the foreign-key side of the relationship. They do not mean collections load eagerly when reading an entity.
- `Product` is not mapped as an entity in this example to stay focused on collection loading; displaying product info can use projections or an added association if needed by the application.

These classes illustrate metadata and data access; real application code must add constructors, write commands, and corresponding business logic.

## 3. `LAZY` is the tool that keeps the graph unloaded

For multi-valued associations, `FetchType.LAZY` is the JPA default and usually the choice to keep.

```java
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<PurchaseOrder> orders;
```

When executing:

```java
Customer customer = entityManager.find(Customer.class, 42L);
String name = customer.getFullName();
```

Hibernate may only need to read the `customer` row. The `orders` collection is represented by a wrapper capable of deferring loading, so **no order query is necessarily issued yet**.

When code requests collection data:

```java
for (PurchaseOrder order : customer.getOrders()) {
    System.out.println(order.getStatus());
}
```

Hibernate usually must initialize the collection via SQL fetching orders belonging to the customer, if not yet initialized. Exact timing depends on fetch plan, cache, and access mechanics.

### 3.1. `LAZY` does not mean “never loaded”

`LAZY` describes a deferral strategy. If code iterates the collection or a serializer calls the getter, data still gets loaded and the graph can still expand.

```java
Customer customer = entityManager.find(Customer.class, 42L);

// Even though the collection is LAZY, this line can force loading the entire set:
int count = customer.getOrders().size();
```

With a standard lazy collection, `size()` can trigger initializing the entire collection, depending on mapping and Hibernate configuration. Do not use `size()` instead of a `COUNT` query when you only need the element count of a large collection.

### 3.2. `EAGER` does not mean “just add one JOIN”

```java
@OneToMany(mappedBy = "customer", fetch = FetchType.EAGER)
private List<PurchaseOrder> orders;
```

`EAGER` requests loading the association in the fetch plan, yet Hibernate may use joins or extra selects. Configuring EAGER limits your ability to bound data for use cases that only need customer, and can cause extra queries, huge result sets, or unintended collection loads.

Therefore, for potentially large multi-valued associations, prefer keeping the default mapping **LAZY** and deciding what additional data to load **per query**.

Note: in JPA, `@ManyToOne` and `@OneToOne` default to `EAGER`; in applications with many associations, explicitly declaring `fetch = FetchType.LAZY` on to-one associations is often worth considering. This remains a JPA-level *hint*, and exact behavior depends on the provider.

## 4. Operations that inadvertently trigger collection loading

Not only `for` loops trigger collection initialization. The following operations can also load data:

| Operation | Risk |
|---|---|
| `customer.getOrders().iterator()` | Iterating the collection usually requires element data |
| `customer.getOrders().size()` | May load the whole collection just to count |
| `customer.getOrders().contains(x)` | May query the collection, depending on configuration |
| `customer.getOrders().stream().map(...).toList()` | Iterates and materializes elements |
| `customer.toString()` printing `orders` | Logging can trigger lazy loading |
| `equals()/hashCode()` comparing collections | Can trigger unintended loading or even recursion |
| JSON serializer calling `getOrders()` | Can serialize the whole relationship and keep walking deeper |
| Template/view accessing `customer.orders` | Can trigger queries during rendering |

Be especially vigilant with code-generation tools:

```java
// Anti-pattern illustration:
// @Data on an entity with orders can generate
// toString/equals/hashCode touching the collection.
```

For Hibernate entities, write `toString` showing only essential basic properties, and design `equals/hashCode` to avoid traversing associations. Do not let logging or serializers decide which data graph gets loaded.

### 4.1. `LazyInitializationException` is not a reason to turn on `EAGER` everywhere

If an entity leaves its persistence context and the application touches an uninitialized lazy collection, Hibernate can throw `LazyInitializationException`.

```java
Customer customer = service.loadCustomer(42L);

// If transaction/Session ended and orders were not loaded:
customer.getOrders().size(); // May throw LazyInitializationException.
```

A hasty fix is switching `orders` to EAGER or keeping the Session open across every layer. That hides the real question: **which order rows does the use case actually need?**

A better organization is selecting the needed data inside the service/repository while the transaction is still active, then returning a DTO containing only what the UI needs.

## 5. The `N+1` problem when iterating lazy collections

Suppose a screen fetches 50 customers:

```java
List<Customer> customers = entityManager.createQuery(
    "select c from Customer c order by c.id",
    Customer.class
).setMaxResults(50)
 .getResultList();

for (Customer customer : customers) {
    System.out.println(customer.getOrders().size());
}
```

Under a standard lazy-collection configuration, Hibernate may execute:

```text
1 query:    SELECT ... FROM customer ORDER BY id LIMIT 50

50 queries: SELECT ... FROM purchase_order WHERE customer_id = ?
            (one extra query per customer)
---------------------------------------------
Total can be 51 queries.
```

This is **`N+1`**: one query fetching the roots plus N queries fetching associations for each root.

If the loop also iterates each `order.getLines()`, query count can grow further with the number of orders, creating multi-level `N+1`.

Crucially, `N+1` and over-fetching too much data are **related yet distinct problems**:

- Batch fetching can reduce query count while still loading every element of those roots' collections.
- Query projections can avoid loading collections altogether when only counts or sums are needed.
- A join fetch can reduce query count while multiplying SQL rows.

Thus, before choosing a technique, determine **whether the output needs detailed records or summary metrics**.

## 6. Start from the data needs of each use case

Do not use one “complete” entity graph for every screen. Identify the exact data needed:

| Use case | Data needed | Suitable access approach |
|---|---|---|
| Customer list | ID, name, order count | Projection/aggregate; paginate customers |
| Customer details | Name, address, 10 most recent orders | Customer + separate query for 10 orders |
| Order list | ID, timestamp, status, customer name | DTO or join to-one; paginate orders |
| Single order details | Order and lines of that single order | Fetch collection of one naturally bounded root |
| Count order lines | A single integer | `COUNT` query, do not call `lines.size()` |
| Check if order has defective lines | Boolean yes/no | `EXISTS`/limited query, do not load all lines |
| Order count report by status | Group + count | `GROUP BY`/aggregate |
| Export millions of records | Controlled sequential stream | Column-selected query, chunk/keyset/stream per policy |

A helpful guiding question: **does the user or business logic truly need every element, or just a subset, a count, or an existence check?**

If only a subset is needed, apply filters and limits in **the database** before Hibernate materializes objects.

## 7. Counting or checking existence only: use aggregate queries

### 7.1. Counting without loading the collection

Avoid:

```java
Customer customer = entityManager.find(Customer.class, 42L);
long count = customer.getOrders().size();
```

If the collection is uninitialized, Hibernate may have to load the list of orders just to return `count`.

Replace with a query:

```java
Long orderCount = entityManager.createQuery(
    "select count(o) from PurchaseOrder o " +
    "where o.customer.id = :customerId",
    Long.class
).setParameter("customerId", 42L)
 .getSingleResult();
```

At the SQL level, the query has equivalent intent:

```sql
SELECT COUNT(*)
FROM purchase_order
WHERE customer_id = 42;
```

The database returns a single number; Hibernate does not instantiate a `PurchaseOrder` entity per row.

With Spring Data JPA:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    long countByCustomerId(Long customerId);

    boolean existsByCustomerIdAndStatus(Long customerId, String status);
}
```

These derived queries align with the `PurchaseOrder.customer` and `PurchaseOrder.status` mappings in the example. For strict performance requirements, inspect the generated SQL because `exists` can be implemented differently across framework versions.

### 7.2. Checking existence

For example, checking whether a customer has any paid order:

```java
List<Long> ids = entityManager.createQuery(
    "select o.id from PurchaseOrder o " +
    "where o.customer.id = :customerId " +
    "and o.status = :status",
    Long.class
).setParameter("customerId", 42L)
 .setParameter("status", "PAID")
 .setMaxResults(1)
 .getResultList();

boolean hasPaidOrder = !ids.isEmpty();
```

The query fetches **at most one ID**; there is no need to load the customer's `orders` list. Similarly, `EXISTS` queries suited to JPA/HQL and your DBMS can be used.

At large scale, an index on `purchase_order(customer_id, status)` can speed up filtering; verify actual effectiveness via execution plans.

## 8. Use DTO projections for list screens

A list screen rarely needs fully managed entities. Select only the columns to return.

Define a DTO:

```java
package com.example.api;

public record CustomerOrderCount(
        Long customerId,
        String fullName,
        long orderCount) {
}
```

JPQL constructor expression:

```java
List<CustomerOrderCount> rows = entityManager.createQuery(
    "select new com.example.api.CustomerOrderCount(" +
    "  c.id, c.fullName, count(o.id)) " +
    "from Customer c " +
    "left join c.orders o " +
    "group by c.id, c.fullName " +
    "order by c.id",
    CustomerOrderCount.class
)
.setMaxResults(50)
.getResultList();
```

Expected result:

| customerId | fullName | orderCount |
|---:|---|---:|
| 1 | Lan | 12 |
| 2 | Minh | 0 |
| 3 | Hoa | 7 |

`left join` retains customers with no orders yet; `count(o.id)` evaluates to 0 for them. The join serves the **aggregate query** and does not turn `c.orders` into an initialized collection in the persistence context.

Note: joining another collection, such as `c.addresses`, can multiply combined rows and inflate `count(o.id)`. In that case consider `count(distinct o.id)`, subqueries, or separate aggregations to preserve semantics.

### 8.1. Projections and entity graphs serve different goals

- **Projection** asks the database for only the columns/values needed for the output.
- **Entity graph/fetch join** loads entities and associations to use as a Hibernate-managed object graph.

If the UI only needs three fields and a count, a DTO projection usually fits far better than loading `Customer` and all `orders`.

You are not forced to materialize every screen as full entities and then map to DTOs by walking associations; doing so triggers loading data before creating the DTO.

## 9. Querying a subset directly instead of calling collection getters

A customer detail page displays only **the 10 most recent orders**. Avoid:

```java
Customer customer = entityManager.find(Customer.class, 42L);

List<PurchaseOrder> latest = customer.getOrders().stream()
    .sorted(Comparator.comparing(
        PurchaseOrder::getCreatedAt).reversed())
    .limit(10)
    .toList();
```

With a normal lazy collection, `stream()` iterates the entire list in Java before sorting. `limit(10)` on the stream **does not make the database return only 10 rows** once the collection is initialized.

Right direction:

```java
List<PurchaseOrder> latest = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.customer.id = :customerId " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setParameter("customerId", 42L)
.setMaxResults(10)
.getResultList();
```

Here the limit is pushed to the database query. `id` acts as a tie-breaker for deterministic order when multiple orders share a timestamp.

With Spring Data JPA, derived query methods or `Pageable` can be used:

```java
List<PurchaseOrder> findTop10ByCustomerIdOrderByCreatedAtDescIdDesc(
    Long customerId);
```

No need to load `Customer.orders` just to take the newest entries. A collection models a relationship; it is not necessarily the optimal API for every query over a subset of that relationship.

## 10. Pagination must happen before initializing collections

### 10.1. Paginating root entities

Order list example:

```java
List<PurchaseOrder> page = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.setFirstResult(0)
.setMaxResults(25)
.getResultList();
```

The query fetches only the 25 orders on the first page. If the UI needs only order info, do not touch `o.getLines()` when building the response. If customer names are needed, a DTO projection can join the to-one `o.customer` without loading all order lines.

### 10.2. Offset pagination vs. keyset pagination

`setFirstResult` + `setMaxResults` usually maps to offset-based pagination. While convenient, large offsets force the database to scan/skip many rows, and concurrent inserts between requests can cause pages to shift.

For large datasets or chronological feeds, *keyset pagination* over the sort-key tuple can be used:

```java
List<PurchaseOrder> next = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "  and (o.createdAt < :lastCreatedAt " +
    "       or (o.createdAt = :lastCreatedAt and o.id < :lastId)) " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.setParameter("lastCreatedAt", cursorCreatedAt)
.setParameter("lastId", cursorId)
.setMaxResults(25)
.getResultList();
```

This query assumes `createdAt` is non-null and both fields sort descending. The `(lastCreatedAt, lastId)` cursor comes from the last element of the previous page. Define a policy for rows inserted, deleted, or updated between page reads.

Keyset pagination bounds **the number of roots** fetched. It does not bound each root's collection size if subsequent code traverses multi-valued associations.

### 10.3. Paginating a child collection separately by parent key

If you want 20 lines of one order, query the child table/entity directly:

```java
List<OrderLine> lines = entityManager.createQuery(
    "select l from OrderLine l " +
    "where l.order.id = :orderId " +
    "order by l.id",
    OrderLine.class
)
.setParameter("orderId", 9001L)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

Do not call `order.getLines()` and then `subList(0, 20)`. `subList` operates only on the collection already in memory; it does not replace a database limit.

## 11. `JOIN FETCH` fits when the full collection is genuinely needed

Some use cases need detailed data: for example, displaying **one order along with all lines of that specific order**. When line counts are expected to be small or domain-bounded, `JOIN FETCH` can work well.

```java
List<PurchaseOrder> results = entityManager.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "where o.id = :orderId",
    PurchaseOrder.class
)
.setParameter("orderId", 9001L)
.getResultList();

PurchaseOrder order = results.isEmpty() ? null : results.get(0);
```

`left join fetch` asks Hibernate to load `lines` alongside the order in the fetch plan. In SQL, an order with 10 lines produces 10 result rows because order columns repeat for each line.

`distinct` in JPQL is commonly used to emphasize distinct root results; in Hibernate 6, Hibernate already deduplicates root entities when materializing collection join fetches, so `distinct` is not a mechanism to limit SQL row counts. Nor does it make the collection “load only a few elements”.

Only fetch when **you truly need the entire collection for that use case**. An order that rarely exceeds 20 lines is very different from an account with millions of transactions; do not apply the same fetch plan to both.

### 11.1. `JOIN FETCH` does not replace pagination for to-many

The following snippet is dangerous:

```java
List<Customer> page = entityManager.createQuery(
    "select c from Customer c " +
    "left join fetch c.orders " +
    "order by c.id",
    Customer.class
)
.setMaxResults(20)
.getResultList();
```

With a one-to-many join, one customer produces multiple SQL rows. Applying SQL `LIMIT 20` directly to joined rows would yield a partial collection or fewer than 20 customers.

Consequently, Hibernate may have to fetch the wide join result and **apply pagination in memory**, or emit warnings/errors depending on configuration. This is unsuitable when `orders` can be large.

Hibernate provides a setting to turn pagination over collection fetch into an error for early detection, such as:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

This is a Hibernate property; check exact name and support in your version. Enabling it helps catch queries that risk pulling huge row counts, though it does not replace proper query design.

### 11.2. Filtering children on a fetch join can produce incomplete collections

Suppose you want only paid orders for each customer. Avoid using a collection fetch join filtered in `WHERE` to simulate a trimmed collection:

```java
// Avoid treating this as loading "orders containing only PAID"
// and then using the managed collection as a complete list.
"select c from Customer c " +
"join fetch c.orders o " +
"where o.status = 'PAID'"
```

In some versions/forms, Hibernate restricts aliasing fetched associations; even when SQL is generated, filtering child rows can leave the collection marked initialized while actually missing elements. This is risky if the persistence context is subsequently used for mutations.

When needing a **filtered subset**, query `PurchaseOrder` directly with `where o.customer.id ... and o.status ...`, with limits if needed. For building DTOs, use a regular join (not fetch) with projections.

## 12. Two-step strategy: paginate roots then load associations by ID set

When a screen genuinely needs **a page of orders and the lines of just those orders**, split into two queries.

**Step 1 — Fetch the page of order IDs**, without fetching collections:

```java
List<Long> orderIds = entityManager.createQuery(
    "select o.id from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    Long.class
)
.setParameter("status", "PAID")
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

**Step 2 — Fetch orders with lines for only those 20 IDs:**

```java
List<PurchaseOrder> orders;

if (orderIds.isEmpty()) {
    orders = List.of();
} else {
    orders = entityManager.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.lines " +
        "where o.id in :ids",
        PurchaseOrder.class
    )
    .setParameter("ids", orderIds)
    .getResultList();
}
```

These two steps bound **the number of roots** fetched. It can still load very many `OrderLine`s if one root has a huge collection; in that case paginate `OrderLine` itself or use a separate DTO design.

### 12.1. Result ordering must be preserved explicitly

SQL `IN (:ids)` does not guarantee rows return in the order of `orderIds`. If the UI needs the paginated order preserved, re-sort in Java using the Step 1 ID list:

```java
Map<Long, PurchaseOrder> byId = orders.stream()
    .collect(Collectors.toMap(PurchaseOrder::getId, o -> o));

List<PurchaseOrder> ordered = orderIds.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

This snippet requires importing `java.util.Map`, `java.util.Objects`, and `java.util.stream.Collectors`, plus a Java version supporting `Stream.toList()`.

In concurrent applications, records can change between the two queries. If a consistent snapshot is required, use an appropriate transaction/isolation policy or query design. The two-step approach must also respect DBMS/driver limits on `IN` parameter list sizes.

## 13. Batch fetching: reducing `N+1` without one huge join

If a use case genuinely needs to read collections of **multiple managed roots**, batch fetching lets Hibernate group lazy association initialization.

Hibernate can be configured with:

```properties
hibernate.default_batch_fetch_size=16
```

Or on a specific association:

```java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<PurchaseOrder> orders = new ArrayList<>();
```

Instead of loading 50 customers and running 50 individual order queries, Hibernate can group customer IDs into batched queries of the shape:

```sql
SELECT ...
FROM purchase_order
WHERE customer_id IN (?, ?, ?, ?, ...);
```

Actual SQL statement count and query shape depend on Hibernate version, association type, and how many roots sit in the persistence context.

**Batch fetching addresses round-trip overhead; it does not limit the total number of loaded elements.** If 50 customers have 100,000 orders total, batching still materializes all 100,000 orders when the application iterates every collection.

Therefore:

- If only `count` is needed: use an aggregate query.
- If only the 10 most recent orders for one customer are needed: query directly with a limit.
- If all orders of 20 customers are needed and sizes are bounded: batch fetch is a solid candidate.
- If a collection can be enormous: use dedicated child queries and pagination rather than expecting batch size to shrink data volume.

Also, batch size is not “bigger is always better”: huge ID lists increase parameter counts, payload sizes, and query resource usage.

## 14. `SUBSELECT` fetching and its limits

Hibernate also offers a subselect collection-loading strategy, for example:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<PurchaseOrder> orders;
```

When the application initializes one customer's collection among roots loaded in a qualifying context, Hibernate can use a subselect based on the root query to load collections for **multiple related customers**.

SQL idea:

```sql
SELECT o.*
FROM purchase_order o
WHERE o.customer_id IN (
    SELECT c.id
    FROM customer c
    WHERE /* root query predicates */
);
```

Exact shape varies with Hibernate and the original query.

The upside is reducing `N+1` for a group of roots. The trade-off is that accessing one collection can load collections for many roots in the persistence context. If the root query is large, subselect fetching can pull too many rows as well.

**`@Fetch(FetchMode.SUBSELECT)` is a Hibernate-specific feature, not a standard JPA annotation.** Choose it once you understand the batch of roots processed together and have measured real gains.

## 15. Avoid simultaneously fetch-joining multiple large collections

Suppose a `Customer` has:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;

@OneToMany(mappedBy = "customer")
private List<AddressRecord> addresses;
```

A query fetching both:

```java
// Do not apply arbitrarily:
"select c from Customer c " +
"left join fetch c.orders " +
"left join fetch c.addresses"
```

If a customer has 100 orders and 8 addresses, the join can produce **100 × 8 = 800 rows** for a single customer. Duplicate columns repeat in SQL before Hibernate constructs entities/collections.

With bag-style associations (e.g., some unindexed `List` mappings allowing duplicates), Hibernate can also throw `MultipleBagFetchException` when trying to fetch multiple bags simultaneously.

Changing every `List` to `Set` merely to dodge the exception **does not eliminate Cartesian product cost**. Collection types should reflect business semantics, while fetch plans should be designed around data volume.

Alternatives:

1. Query bounded roots.
2. Fetch or batch the primary required collection.
3. Query the second collection separately when genuinely needed.
4. For overview screens, use DTO projections instead of assembling the entire graph.

When multiple collections exist, it is often much easier to control if displayed in separate UI sections, each backed by its own bounded query.

## 16. `@EntityGraph` and per-use-case fetch plans

JPA `EntityGraph` lets you request fetching specific associations at query execution time rather than hardcoding `EAGER` on the mapping globally.

For instance, loading an order's customer for a list page:

```java
EntityGraph<PurchaseOrder> graph =
    entityManager.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setHint("jakarta.persistence.fetchgraph", graph)
.setMaxResults(25)
.getResultList();
```

Here `customer` is a **to-one association**. Fetching a to-one normally does not multiply root rows like fetching a multi-valued collection. Still, inspect generated SQL since providers can pick different join/select strategies.

If the graph includes `lines` (a to-many collection), the same pagination and row-multiplication risks apply as with collection fetch joins. **Entity graphs do not magically make collection fetching safe to paginate.**

Distinguishing the two hints:

- `jakarta.persistence.fetchgraph` treats the graph as defining which associations are eager for the query; exact lazy/eager semantics still depend on JPA/provider.
- `jakarta.persistence.loadgraph` extends default fetch requirements with the associations added to the graph.

When working with Hibernate, inspect actual queries and tailor a fetch plan per endpoint instead of reusing one “full” graph across the entire application.

### 16.1. Spring Data JPA `@EntityGraph`

Repository example:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = "customer")
    List<PurchaseOrder> findTop25ByOrderByCreatedAtDescIdDesc();
}
```

This illustrates fetching a to-one over a bounded root set. Do not turn it into `attributePaths = {"customer", "lines", "lines.product"}` on every method without evaluating collection sizes and needs.

## 17. Serialization and APIs: do not return entity graphs unexpectedly

A controller returning an entity directly can trigger several issues:

```java
@GetMapping("/customers/{id}")
public Customer getCustomer(@PathVariable Long id) {
    return customerRepository.findById(id).orElseThrow();
}
```

Depending on serializer configuration and persistence context closure, the system may:

- Call `getOrders()` and load all orders.
- Walk from order back to customer and trigger reference cycles during serialization.
- Continue walking to `lines`, `product`, `tags`, expanding the graph further.
- Throw `LazyInitializationException` if a collection is unloaded and the Session has closed.
- Run many queries after the service layer appeared to have finished.

The right solution is **defining response contracts with DTOs**:

```java
public record CustomerSummaryResponse(
        Long id,
        String fullName,
        long orderCount) {
}
```

The controller or service fetches DTOs via projections/aggregate queries as in Section 8. If an endpoint needs the latest orders, the response can contain a small DTO list fetched via a query with `setMaxResults(10)`.

`@JsonIgnore` on a collection can suppress a branch during serialization, yet it only controls JSON rendering; it does not replace bounded queries or proper fetch plans for the domain.

Do not call `Hibernate.initialize(customer.getOrders())` at the end of every request as a “JSON prep” step, because that call actively loads the entire collection.

## 18. Transaction boundaries, Open Session in View, and lazy loading

Hibernate can only initialize lazy associations through an active persistence context/Session when database access is needed. There are two opposite anti-patterns:

1. Closing the Session and letting controllers/serializers touch unloaded collections, causing `LazyInitializationException`.
2. Keeping the Session open across the entire web request and letting templates/serializers trigger extra queries, causing uncontrolled data loading.

In Spring applications, *Open Session in View* (OSIV) extends the persistence context across HTTP rendering. OSIV can make lazy loading “seem to work” in controllers/views, while hiding queries triggered outside the service and making load unpredictable.

A cleaner architecture:

```text
HTTP request
  -> Service @Transactional(readOnly = true)
      -> Repository: query with predicates + limit/projection
      -> Build DTO inside explicit data-reading boundary
  -> Transaction completes
  -> Controller returns fully populated DTO
```

Service example:

```java
@Service
public class CustomerQueryService {

    private final CustomerRepository customers;
    private final PurchaseOrderRepository orders;

    public CustomerQueryService(
            CustomerRepository customers,
            PurchaseOrderRepository orders) {
        this.customers = customers;
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public CustomerDetailResponse getDetail(Long customerId) {
        Customer customer = customers.findById(customerId)
            .orElseThrow();

        List<PurchaseOrderPreview> latest =
            orders.findRecentPreviews(customerId, PageRequest.of(0, 10));

        return new CustomerDetailResponse(
            customer.getId(),
            customer.getFullName(),
            latest
        );
    }
}
```

This snippet illustrates layering: `CustomerRepository`, `PurchaseOrderPreview`, `CustomerDetailResponse`, and `findRecentPreviews` must be declared per your project. The repository method fetching previews should use projections/queries with a database limit, **not take all of `customer.getOrders()` and slice in Java**.

### 18.1. `readOnly = true` does not automatically bound data

`@Transactional(readOnly = true)` hints to the transaction manager/provider to optimize read handling per configuration. It does not append `LIMIT` to queries or trim collections automatically. Data bounds must be expressed in queries and response models.

## 19. When processing very large datasets

If a business requirement genuinely must process hundreds of thousands of records, avoid:

```java
Customer customer = entityManager.find(Customer.class, id);

for (PurchaseOrder order : customer.getOrders()) {
    // Processing an unbounded volume of data.
}
```

A long-lived persistence context accumulates many managed entities, increasing memory usage, dirty-checking cost, and the risk of holding transactions/connections open too long.

Design approaches:

- **Chunking:** process ID pages with explicit bounds.
- **Keyset pagination:** advance from the last key instead of huge offsets.
- **Projections:** read only fields needed for processing instead of full entities.
- **Short transactions:** split work into units with clean commit boundaries.
- **Bulk SQL/JPQL:** when updating by condition without needing per-entity lifecycle logic, consider bulk operations.
- **Streaming/scrolling:** use when driver, DBMS, transaction, and fetch size support it, closing resources properly.

Example chunk query by ID:

```java
List<Long> ids = entityManager.createQuery(
    "select o.id from PurchaseOrder o " +
    "where o.id > :lastId " +
    "order by o.id",
    Long.class
)
.setParameter("lastId", lastId)
.setMaxResults(500)
.getResultList();
```

The application processes each chunk and advances the cursor. If loading entities for processing, coordinate `flush`/`clear` and transactions carefully inside the job; do not call `clear()` arbitrarily while other entities needed in the same unit of work remain active.

### 19.1. Bulk updates do not iterate collections

Suppose all overdue orders must transition status:

```java
int changed = entityManager.createQuery(
    "update PurchaseOrder o " +
    "set o.status = :newStatus " +
    "where o.status = :oldStatus " +
    "and o.createdAt < :deadline"
)
.setParameter("newStatus", "EXPIRED")
.setParameter("oldStatus", "PENDING")
.setParameter("deadline", deadline)
.executeUpdate();
```

No need to load all customers and iterate `getOrders()` to update orders one by one.

However, bulk JPQL operates directly on the database and differs from mutating managed entities: it may not synchronize state already in the persistence context, does not invoke per-entity lifecycle callbacks, and requires considering versioning/auditing/caching. Use it when the business accepts these semantics and structure transactions accordingly.

## 20. Measure actual performance before picking a fetch strategy

An effective fetch plan relies on real metrics, not annotations alone. Things to observe:

| Metric | Question to answer |
|---|---|
| SQL queries per request | Are there `N+1` or duplicate queries? |
| Returned rows per query | Is a join fetch multiplying rows? |
| Query duration | Which SQL statement is slow or waiting on locks? |
| Payload size | Are we fetching more columns/entities than the endpoint needs? |
| Loaded object/collection count | Is the persistence context growing beyond what is needed? |
| Memory/GC | Are there heap spikes during list processing or exports? |
| Connection pool active/waiting | Are transactions held open long due to huge graphs? |
| Percentile latency | Does an endpoint spike badly for customers with massive collections? |

Hibernate exposes metrics via `Statistics` when enabled, and applications can use SQL logging, APM, tracing, connection pool metrics, and DBMS execution plans to investigate. Enable logging within controlled scopes and avoid logging sensitive data in SQL bind parameters.

Example test-environment configuration for statistics:

```properties
hibernate.generate_statistics=true
```

In Spring Boot, pass it via `spring.jpa.properties.hibernate.generate_statistics=true`. Gathering statistics has some overhead; use it for observability rather than treating it as an optimization itself.

### 20.1. Questions to answer when a query is slow

1. Is the query selecting **root entities** or implicitly materializing associations?
2. Is there a `JOIN FETCH` to an unbounded-cardinality collection?
3. Is pagination happening in the **database** or in memory?
4. Are multiple lazy collections being initialized inside a loop?
5. Does the query only need count/exists/aggregate while returning full entities?
6. How many children can a root have in the **worst case**, not just the average?
7. Are filters by tenant, permission, status, or time range applied before loading?
8. Do filter and join columns have appropriate indexes?

Merely increasing cache sizes, batch sizes, or pool connections will not solve the root cause if the endpoint requests an entire graph it never uses.

## 21. Design mistakes to avoid

### 21.1. “Use `EAGER` to avoid `LazyInitializationException`”

`EAGER` can force loading collections in use cases that do not need them, increasing `N+1` risk or joined row explosion. Instead, identify needed data while the transaction is active and return DTOs or deliberate fetch plans.

### 21.2. “`JOIN FETCH` every relationship to get down to one SQL statement”

One SQL statement joining multiple collections can create a Cartesian product. Fewer queries do not mean lower total cost. Use projections, per-branch fetches, or batching based on context.

### 21.3. “Load the collection and `limit` with Java Streams”

Calling `limit` after `customer.getOrders().stream()` only trims results **after the collection has already loaded**. Apply `WHERE`, `ORDER BY`, and `setMaxResults` on the query fetching the children.

### 21.4. “Switching `List` to `Set` fixes everything”

`Set` enforces duplicate-free semantics, yet does not stop multi-collection joins from multiplying SQL rows. Do not distort the domain model just to dodge `MultipleBagFetchException`.

### 21.5. “`@BatchSize` guarantees small data volume”

Batch size mainly controls **how many associations initialize per batch**, not how many children each association holds. Use child queries and pagination when collections can be large.

### 21.6. “Caching fixes every query”

Caching can reduce queries in certain situations, yet still carries storage, consistency, and large-graph materialization costs. Caching large or frequently mutated collections can backfire.

### 21.7. “Returning a DTO mapped from entities is enough”

If the DTO is built by iterating full lazy collections beforehand, switching to DTOs **does not reduce fetched data**. Prefer bounded projections/queries from the repository and construct DTOs from just those results.

## 22. Practice exercise: designing an order list endpoint

Problem: an admin screen has these requirements:

- View at most the 25 most recent orders of a customer.
- Each row shows order ID, creation date, status, and **line item count**.
- Clicking an order opens a detail page showing at most the first 30 line items.
- An order can contain tens of thousands of lines from data integrations, so never load all lines just to render page one.
- Users can view the next page of line items ordered by ID.

### 22.1. Common wrong approach

```java
Customer customer = entityManager.find(Customer.class, customerId);

List<OrderRow> rows = customer.getOrders().stream()
    .sorted(Comparator.comparing(
        PurchaseOrder::getCreatedAt).reversed())
    .limit(25)
    .map(order -> new OrderRow(
        order.getId(),
        order.getCreatedAt(),
        order.getStatus(),
        order.getLines().size()))
    .toList();
```

Why is this wrong?

1. `customer.getOrders()` can load **all** orders of the customer.
2. `sorted` and `limit` run in Java only after data is loaded.
3. `order.getLines().size()` can initialize a massive collection for **each** of the 25 selected orders.
4. UI output is tiny while DB/memory cost is huge, even hitting multi-level `N+1`.

### 22.2. Designing the query for the list screen

Define a projection:

```java
public record OrderRow(
        Long id,
        java.time.LocalDateTime createdAt,
        String status,
        long lineCount) {
}
```

Aggregate query:

```java
List<OrderRow> rows = entityManager.createQuery(
    "select new com.example.api.OrderRow(" +
    "  o.id, o.createdAt, o.status, count(l.id)) " +
    "from PurchaseOrder o " +
    "left join o.lines l " +
    "where o.customer.id = :customerId " +
    "group by o.id, o.createdAt, o.status " +
    "order by o.createdAt desc, o.id desc",
    OrderRow.class
)
.setParameter("customerId", customerId)
.setMaxResults(25)
.getResultList();
```

Adjust `OrderRow`'s package to match your real project for the constructor expression. This query constructs only `OrderRow`s without forcing Hibernate to materialize the `lines` collection. The database still computes the aggregate; for very large datasets, consider a two-step query, indexes, or summary tables/materialized counts depending on needs.

### 22.3. Designing the query for the line-item detail page

Fetch order metadata via a single query or `find`:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, orderId);
```

If verifying that the order belongs to the current customer, **check permissions/tenant** in the query or security layer before reading children. Having a valid ID alone does not grant read access.

Then fetch the first page of `OrderLine`s:

```java
List<OrderLine> firstLines = entityManager.createQuery(
    "select l from OrderLine l " +
    "where l.order.id = :orderId " +
    "order by l.id",
    OrderLine.class
)
.setParameter("orderId", orderId)
.setMaxResults(30)
.getResultList();
```

Next page:

```java
List<OrderLine> nextLines = entityManager.createQuery(
    "select l from OrderLine l " +
    "where l.order.id = :orderId and l.id > :lastLineId " +
    "order by l.id",
    OrderLine.class
)
.setParameter("orderId", orderId)
.setParameter("lastLineId", lastLineId)
.setMaxResults(30)
.getResultList();
```

Neither query needs to call `order.getLines()`. Only the child rows for the page currently viewed are loaded.

### 22.4. Self-check questions

1. Why is `@OneToMany(fetch = LAZY)` necessary yet insufficient to prevent loading large datasets?
2. Why is `customer.getOrders().stream().limit(25)` not equivalent to `setMaxResults(25)` on a query?
3. If you only want each order's line count, should you use `lines.size()` or a `COUNT` projection?
4. Why should you not add `left join fetch o.lines` to a list query with `setMaxResults(25)`?
5. If a screen truly needs 20 orders with all their lines and each order has at most 5 lines, what approach can work?
6. When viewing the next page of lines, why use a deterministic sort including a secondary key or primary key?

**Suggested answers:**

1. Because other code, serializers, logging, or collection traversal can still initialize it. `LAZY` only defers loading; it places no row-count bound.
2. Streams operate on collection elements already loaded into Java; query limits instruct the database to bound the result set before materialization.
3. Use an aggregate `COUNT` in a query, or count via repository, to avoid loading the collection.
4. Collection fetch joins multiply SQL rows, and root pagination may be done in memory by Hibernate or throw an error.
5. A two-step strategy can work: paginate 20 root IDs, then fetch lines for just those 20 IDs; measure actual row counts.
6. If order is non-deterministic or multiple rows tie on the sort attribute, cursors/offsets can skip or repeat elements; adding ID as a tie-breaker makes order deterministic.

## 23. Principles to apply in projects

- **Start with the output data**, identifying whether the screen or logic needs roots, subsets, counts, existence checks, or full collections.
- **Keep multi-valued associations LAZY** in shared mappings; apply per-query fetch plans when needed.
- **Do not treat `LAZY` as a data-size limit**: Java operations, serializers, and logging can still trigger loading.
- **Use `COUNT`, `EXISTS`, and DTO projections** when child entities are not needed.
- **Query child entities directly with filters and pagination** when only a small slice of a collection is needed.
- **Be cautious combining collection fetch joins with pagination**; use two-step strategies or split queries.
- **Do not fetch multiple large collections at once** without understanding row multiplication and Hibernate bag limits.
- **Batch/subselect fetching reduces round-trips**, yet does not shrink total child count once entire collections initialize.
- **Bound persistence context and transaction lifetimes**; avoid retaining huge graphs in memory.
- **Observe query counts, row counts, and loaded object counts**, then pick strategies matching real data.

In Hibernate, you do not need—and should not try—to always load full object graphs just to represent Java relationships properly. **Associations describe data navigability, whereas each use case's queries decide what data actually gets loaded.** Separating those two roles prevents `N+1`, avoids giant join results, and keeps resource usage predictable as data scales.
