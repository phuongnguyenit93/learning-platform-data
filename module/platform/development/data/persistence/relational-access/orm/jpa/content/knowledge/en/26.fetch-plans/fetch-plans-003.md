# Distinguishing the EAGER Requirement and the LAZY Hint Within the Standard Scope

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Fetch Plans

When mapping relationships in JPA, an important question is: **when retrieving an entity from the database, when are its attributes and related entities loaded into memory?** If too much data is loaded, the system wastes SQL, memory, and response time. If too little is loaded, the code may issue bursts of queries when accessing associations or fail after the persistence context has closed.

JPA provides the `FetchType` enum with two values:

- **`FetchType.EAGER`:** a **requirement on the persistence provider** that related data must be loaded early according to the mapping's fetch semantics.
- **`FetchType.LAZY`:** a **hint to the persistence provider** that related data should be deferred until it needs to be accessed.

This distinction is **standard (specification-level)**, not merely a Hibernate habit. A provider is permitted to load a `LAZY`-declared association early in appropriate situations; conversely, `EAGER` expresses a stronger commitment that the data must be loaded.

Another common misconception: `EAGER` **does not equate to an SQL JOIN**. The provider can load it via a JOIN, separate SELECTs, batch fetching, or another strategy. Thus, an EAGER mapping can still produce the **N+1 queries** phenomenon, and a LAZY mapping does not guarantee that the initial query will avoid touching the related table.

This lesson focuses on understanding the JPA standard, association defaults, building **use-case-specific fetch plans**, methods for observing SQL, and portability limits of annotations.

---

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the difference in **strictness** between `FetchType.EAGER` and `FetchType.LAZY`.
2. State the exact default fetch values of `@Basic`, `@ManyToOne`, `@OneToOne`, `@OneToMany`, `@ManyToMany`, and `@ElementCollection`.
3. Distinguish **when data is loaded** from **how it is loaded** (JOIN, separate SELECT, batch, subselect).
4. Understand why EAGER **can** cause N+1 and LAZY **can also** lead to N+1.
5. Know when an unloaded LAZY field or association can fail after the context closes.
6. Distinguish fetch from cascade, orphanRemoval, and foreign-key ownership.
7. Use JPQL `JOIN FETCH` to load associations intentionally in one query.
8. Use JPA Entity Graphs with `jakarta.persistence.fetchgraph` and `jakarta.persistence.loadgraph` to design dynamic fetch plans.
9. Understand the limits of collection fetch joins combined with pagination.
10. Use `PersistenceUnitUtil.isLoaded` and SQL logging to observe loaded state without relying on assumptions.
11. Recognize cases where LAZY is not efficiently supported without proper bytecode enhancement/proxies.
12. Make mapping decisions based on use cases, object graph size, and transaction boundaries.

## 2. The fetch plan concept

A **fetch plan** is a plan specifying **which data needs to be brought into the persistence context during a query or entity access operation**.

Suppose:

```text
Customer
   |
   +-- orders: List<PurchaseOrder>
                      |
                      +-- lines: List<OrderLine>
                      |
                      +-- customer: Customer
```

When a Customer list screen is needed, the application may only need:

```text
customer.id
customer.fullName
```

When viewing details of a PurchaseOrder, the application needs:

```text
order.id
order.orderNumber
order.customer.fullName
order.lines[].sku
order.lines[].quantity
```

If every association is configured EAGER to "avoid lazy errors," the list screen may accidentally load thousands of unused Orders and OrderLines. Conversely, if every association is LAZY yet code traverses them entity by entity, N+1 SELECTs can arise.

**No single fixed fetch plan fits every use case.** Static fetch types are the starting point; JPQL, entity graphs, and DTO projections let you adjust loading paths per query.

## 3. Two different meanings of EAGER and LAZY

### 3.1. EAGER is a requirement

When an association is declared:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

the JPA provider must fulfill the **eagerly fetch** requirement for the association per specification semantics and loading context. This is not merely a suggestion that the provider is free to ignore like LAZY.

However, **JPA does not force the provider to use strictly one SQL JOIN**. It can:

- JOIN the `customers` table into the `purchase_orders` SELECT.
- SELECT `PurchaseOrder` first and then SELECT `Customer` separately.
- Use batch loading or another suitable strategy.
- Reuse a Customer already managed in the same persistence context instead of querying again.
- Apply hints/entity graphs appropriate to the context and provider.

Consequently, **EAGER is about data being ready, not specifying the exact number of SQL statements**.

### 3.2. LAZY is a hint

When declaring:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

the application asks the provider to **prefer deferring** loading Customer until the association is accessed.

However, in the JPA specification, LAZY is a **hint**, not an absolute guarantee that the provider must not load Customer immediately. The provider may eagerly fetch the association even though the mapping specifies LAZY.

Common reasons:

- The provider does not support effective lazy loading for that attribute/mapping kind.
- Necessary bytecode enhancement is missing.
- Proxy structure does not fit a particular relationship case.
- The query includes `JOIN FETCH` or an entity graph requesting loading.
- The persistence context already holds the related entity, requiring no new query.
- The provider chooses an eager loading plan permitted by the specification.

Therefore, do not write tests assuming: "LAZY annotation means `isLoaded` **must be false** right after `find`." Verify actual provider behavior and interpret correctly that LAZY creates no mandatory constraint.

### 3.3. Core comparison table

| Criterion | FetchType.EAGER | FetchType.LAZY |
|---|---|---|
| Specification level | **Requirement** on mapping/provider | Optimization **hint** |
| Intent | Load association/attribute early | Defer until needed |
| Can provider choose to load early? | Early load is already requested | Yes |
| Forces JOIN? | **No** | **No** |
| Forces single SQL? | **No** | **No** |
| Guarantees avoiding N+1? | No | No |
| Guarantees no initial related SELECT? | No | No |
| Adjustable per query? | Yes, via standard fetch-plan tools and provider support | Yes |
| Guarantees whole graph works after context closes? | No, only within the scope of loaded attributes | No |
| Related to cascade PERSIST/REMOVE? | Not directly | Not directly |

**Takeaway:** **EAGER does not equal JOIN; LAZY does not equal "definitely not loaded yet."**

---

## 4. Default fetch values by annotation

When `fetch = ...` is omitted, JPA uses the default defined by the mapping annotation.

| Annotation | Default FetchType | Notes |
|---|---|---|
| `@Basic` | **EAGER** | Covers many basic attributes like String, Integer |
| `@ManyToOne` | **EAGER** | Many-to-one relationship |
| `@OneToOne` | **EAGER** | One-to-one relationship |
| `@OneToMany` | **LAZY** | One-to-many collection |
| `@ManyToMany` | **LAZY** | Many-to-many collection |
| `@ElementCollection` | **LAZY** | Collection of basic/embeddable values |

Example:

```java
@ManyToOne
private Customer customer;
```

is metadata-equivalent to declaring the default `fetch = FetchType.EAGER`.

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

has the default `fetch = FetchType.LAZY`.

### 4.1. @ManyToOne and @OneToOne default to EAGER

This can be surprising because business applications often have dense one-to-many/many-to-one relationships. A query fetching 100 Orders with an EAGER customer can require the provider to fetch Customers for those Orders, even when the screen only displays order numbers.

Do not conclude that every Order executes a separate SELECT; if Customers share IDs, the first-level cache or another fetch strategy can reduce SELECTs. Still, the risk of unwanted extra SQL is real.

### 4.2. @OneToMany and @ManyToMany default to LAZY

For collections, automatically loading every related element is often very expensive. Hence the default is a LAZY hint.

However, if a query uses a fetch join or entity graph, the collection can still be loaded immediately. A LAZY annotation does not forbid a dynamic fetch plan from specifying EAGER for a specific use case.

### 4.3. @Basic defaults to EAGER

`@Basic` applies to basic fields:

```java
@Basic
@Column(name = "display_name")
private String displayName;
```

`@Basic` defaults to EAGER. If there is a very large field:

```java
@Lob
@Basic(fetch = FetchType.LAZY)
private String largeDescription;
```

this is a **hint to defer**, which does not necessarily work effectively on every provider. With some Hibernate mappings, **bytecode enhancement** is needed for basic-attribute lazy loading to work as expected.

Do not treat `@Lob` as automatically equivalent to LAZY. The `@Lob` annotation describes a large data type; it does not replace defining a fetch plan.

### 4.4. Does @Embedded have fetch?

`@Embedded` describes an embeddable embedded in the entity and has no `fetch` attribute like the association annotations above. Persistent attributes inside the embeddable have their own mappings/semantics. Do not view an `@Embedded` value object like an entity association needing a separate SELECT just because Java code has an object reference.

---

## 5. Entity example to observe fetch plans

We use three entities:

- `Customer`.
- `PurchaseOrder`.
- `OrderLine`.

Schema:

```text
customers
  id (PK)
  full_name

purchase_orders
  id (PK)
  order_number
  customer_id (FK -> customers.id)
  status

order_lines
  id (PK)
  order_id (FK -> purchase_orders.id)
  sku
  quantity
```

Relationships:

```text
Customer 1 ------ N PurchaseOrder
PurchaseOrder 1 -- N OrderLine

PurchaseOrder.customer     @ManyToOne
Customer.orders            @OneToMany
PurchaseOrder.lines        @OneToMany
OrderLine.order            @ManyToOne
```

### 5.1. Customer entity

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {
        // JPA
    }

    public Customer(String fullName) {
        this.fullName = Objects.requireNonNull(fullName);
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public List<PurchaseOrder> getOrders() {
        return orders;
    }
}
```

`fetch` is omitted on `Customer.orders`, so the annotation defaults to **LAZY**.

### 5.2. PurchaseOrder entity: intentionally setting ManyToOne to LAZY

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, length = 40)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
        // JPA
    }

    public PurchaseOrder(String orderNumber, Customer customer) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.customer = Objects.requireNonNull(customer);
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

In this example, `@ManyToOne(fetch=LAZY)` is an **explicit decision** replacing the EAGER default. It expresses the intent that most Order queries do not need Customer.

However, JPA still allows the provider to eagerly fetch Customer. To measure actual loading, inspect SQL or loaded state on the chosen provider.

### 5.3. OrderLine entity

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false, length = 60)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {
        // JPA
    }

    public OrderLine(
            PurchaseOrder order,
            String sku,
            int quantity) {

        this.order = Objects.requireNonNull(order);
        this.sku = Objects.requireNonNull(sku);

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public PurchaseOrder getOrder() {
        return order;
    }
}
```

In the illustrative code, cascade persist is not declared and bidirectional helper methods are omitted. When creating test data, persist Customer/Order/Line in the appropriate order and set both Java references/collections consistently if the application uses both sides. That does not change the fetch plan lesson.

### 5.4. Reference SQL DDL

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(60) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

The DDL uses identity syntax for illustration; DBMS dialects may differ. The fetch plan is an ORM mechanism, not a schema constraint.

---

## 6. What does FetchType decide, and what does it not decide?

### 6.1. FetchType decides loading intent

Example:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

intent: Customer is ready early when Order is loaded per mapping.

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

intent: Customer may be deferred until access is needed.

### 6.2. FetchType does not dictate that SQL must be a JOIN

EAGER can generate:

```sql
SELECT o.id, o.order_number, c.id, c.full_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = ?;
```

But it can also generate:

```sql
SELECT o.id, o.order_number, o.customer_id
FROM purchase_orders o
WHERE o.id = ?;

SELECT c.id, c.full_name
FROM customers c
WHERE c.id = ?;
```

Both are illustrative SQL, not a promise of a provider's exact SQL. EAGER semantics do not mandate a single JOIN.

### 6.3. FetchType does not dictate transactions

Whether EAGER or LAZY is used, reading data still depends on the EntityManager, transaction/connection, and database isolation. `fetch=EAGER` does not automatically create a long transaction; `fetch=LAZY` does not automatically keep the EntityManager open after the caller closes it.

### 6.4. FetchType is not cascade

`fetch` decides **when related data is loaded**. `cascade` decides **which lifecycle operations propagate**:

```java
@ManyToOne(
    fetch = FetchType.LAZY,
    cascade = CascadeType.MERGE
)
private Customer customer;
```

Here:

- LAZY describes the fetch hint.
- MERGE describes propagation of the merge operation.
- The two attributes do not replace each other.

Similarly, `orphanRemoval` concerns deleting a child when removed from the association, and does not itself determine the fetch type.

---

## 7. EAGER can still cause N+1

Suppose `PurchaseOrder.customer` is left at its EAGER default:

```java
@ManyToOne
private Customer customer;
```

The application runs:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

If the provider chooses to SELECT Orders and then SELECT Customer for each association not yet in the context, the SQL can look like:

```text
SELECT orders                           1 query
SELECT customer for order 1            1 query
SELECT customer for order 2            1 query
SELECT customer for order 3            1 query
...
SELECT customer for order N            N queries

Total: potentially ~ 1 + N queries
```

To state it accurately:

- This is a **possible scenario**, not a guarantee that every EAGER mapping causes N+1.
- If multiple Orders reference the same Customer, the first-level cache can reduce queries.
- If the provider chooses JOIN/batching, the query count differs.
- EAGER is an early-loading requirement; the provider still decides the fetch strategy.

### 7.1. Why is N+1 not solely a LAZY problem?

Many people think "N+1 is caused by LAZY, so switch everything to EAGER." Yet default EAGER on `@ManyToOne` itself can generate secondary SELECTs. Switching all mappings to EAGER can **increase** query counts and unwanted data loading.

### 7.2. A better design approach

If the Order list only needs:

```text
id, orderNumber
```

use a DTO projection instead of loading the full entity graph.

If Customer name is also needed, use a fetch join or a projection selecting only those columns.

**Optimization must be based on the data the use case actually needs**, not on assumptions that LAZY or EAGER is always faster.

---

## 8. LAZY can also cause N+1

Suppose `PurchaseOrder.customer` is set to LAZY:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

Query fetching the Order list:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

Then code runs:

```java
for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getFullName());
}
```

When Customer has not been loaded early, each access to `getFullName()` can trigger a related SELECT. With many distinct Customers, N+1 can occur.

### 8.1. The issue is not "lazy" vs. "eager" loading

- LAZY is useful when an association is **rarely used**.
- When a use case **definitely needs the association**, include it in that query's fetch plan.
- EAGER is useful for attributes truly always needed by contract, though static EAGER mappings on deep graphs easily cause over-fetching.

A sensible setup is usually:

1. Static mappings keep large or infrequently needed relationships LAZY.
2. Specific queries use `JOIN FETCH`, entity graphs, or DTOs to retrieve the exact data needed.
3. Measure SQL to confirm effectiveness.

---

## 9. JPQL JOIN differs from JOIN FETCH

This is a fundamental distinction.

### 9.1. Regular JOIN

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.fullName LIKE :prefix
```

`JOIN` here enables **filtering** by Customer. It is not a standard requirement forcing the provider to initialize `o.customer` fully when returning Orders.

The provider may use an SQL JOIN for filtering while keeping the association LAZY under the fetch plan.

### 9.2. JOIN FETCH

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.id = :orderId
```

`JOIN FETCH` expresses a requirement to load the `customer` association together with the Order results in this query. This is how you write a **use-case fetch plan** without changing the static mapping of `PurchaseOrder.customer`.

### 9.3. LEFT JOIN FETCH

If the association might not exist:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.customer
WHERE o.id = :orderId
```

`LEFT JOIN FETCH` keeps the Order even if there is no matching Customer (for mappings permitting optionality). In our example entity with `optional=false`, Customer must exist; still, the `LEFT JOIN FETCH` syntax illustrates the difference between inner and outer joins.

### 9.4. JOIN FETCH does not guarantee strictly one SQL JOIN

`JOIN FETCH` is a JPQL directive for an association to be loaded alongside results. Actual SQL may be constructed by the provider using an appropriate strategy, though the intent is an explicit fetch. It can also enlarge the result set when fetching collections.

### 9.5. Do not alias fetch joins like regular JOINs in portable JPQL

The simple standard way:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
```

Some HQL extensions allow aliasing on a fetch join or filtering the fetched collection directly. Do not rely on those extended syntaxes if portability across JPQL is required.

To filter on a related entity, use a separate regular JOIN or an appropriate path expression; consider semantics and cost carefully.

---

## 10. Collection JOIN FETCH: useful but with limits

Example loading Order together with its Lines:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :orderId
```

The result is an Order with its `lines` collection loaded for the detail use case.

### 10.1. Why is DISTINCT present?

A one-to-many SQL JOIN produces multiple rows:

```text
Order#10 + Line#100
Order#10 + Line#101
Order#10 + Line#102
```

At the SQL level, the same Order columns repeat for each Line. In JPQL, `DISTINCT` requests deduplicating the entity results. How providers handle SQL DISTINCT and in-memory deduplication can vary by version.

More importantly, the SQL row count can still grow with child count. `DISTINCT` in JPQL **does not remove the JOIN cost**.

### 10.2. JOIN FETCHing multiple collections can cause Cartesian explosion

If Order has:

```text
Order.lines: 20 elements
Order.events: 15 elements
```

and a query fetch-joins both collections in the same SQL, row counts can reach:

```text
20 × 15 = 300 rows for one Order
```

This is a consequence of multiplying collections in a JOIN. Providers also have specific restrictions; for instance, Hibernate may disallow fetching multiple bag collections simultaneously in some mappings.

**Do not use JOIN FETCH for every collection just to avoid lazy loading.** Consider splitting queries, batch loading, sensible entity graphs, and DTO aggregation.

---

## 11. Pagination with collection JOIN FETCH

A list query:

```java
List<PurchaseOrder> page = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.id
    """,
    PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

can run into issues:

- The SQL JOIN produces multiple rows per root Order.
- Applying LIMIT/OFFSET directly to SQL rows can produce incomplete collections or an incorrect number of roots on the page.
- Some providers may paginate in memory or emit a warning/error.
- Performance outcomes are non-portable and often costlier than expected.

### 11.1. Two-step pattern

A practical strategy:

**Step 1:** fetch the exact root IDs for the page.

```jpql
SELECT o.id
FROM PurchaseOrder o
ORDER BY o.id
```

Use `setFirstResult`/`setMaxResults` for the ID page.

**Step 2:** load Orders and Lines for the selected IDs:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

Then sort the results according to the ID page order in the application if needed, because `IN` **does not preserve** the ID list order automatically.

This is just one strategy; for large datasets, keyset pagination, collection batch fetching, or DTO queries may be better. Do not assume a single fetch-join "trick" solves every pagination requirement.

---

## 12. Entity Graph: dynamic fetch plans in the JPA standard

JPA provides **Entity Graph** to specify which attributes need to be fetched per operation.

Example in Java:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer", "lines");
```

This graph indicates Order needs Customer and Lines in the fetch plan.

### 12.1. Using with EntityManager.find()

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer", "lines");

Map<String, Object> hints = new HashMap<>();
hints.put("jakarta.persistence.fetchgraph", graph);

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId, hints);
```

Required imports:

```java
import jakarta.persistence.EntityGraph;
import java.util.HashMap;
import java.util.Map;
```

This uses a **dynamic fetch graph** for a single `find` operation without editing static fetch annotations on the entity.

### 12.2. Using with a JPQL query

```java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.id = :id",
    PurchaseOrder.class);

query.setParameter("id", orderId);

query.setHint("jakarta.persistence.loadgraph", graph);

PurchaseOrder result = query.getSingleResult();
```

In Jakarta Persistence, hint names use the `jakarta.persistence` prefix. In older JPA applications using the `javax.persistence` namespace, hint names and imports differ. Do not mix the two namespaces arbitrarily in the same configuration.

---

## 13. How do fetchgraph and loadgraph differ?

Two standard hints:

- `jakarta.persistence.fetchgraph`
- `jakarta.persistence.loadgraph`

They have different semantics.

### 13.1. fetchgraph

When using `fetchgraph`:

- Attributes listed as **attribute nodes** in the graph are treated as EAGER for the fetch plan.
- Attributes **not listed** are treated as LAZY under fetch-graph semantics.
- However, the provider **is allowed to fetch additional state** outside the graph, so a minimal graph does not give an absolute guarantee about SQL or the unloaded state of every unlisted field.

Example graph containing only Customer:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

query.setHint("jakarta.persistence.fetchgraph", graph);
```

Intent: Customer is needed for the use case; Lines are not requested.

### 13.2. loadgraph

When using `loadgraph`:

- Listed attributes are loaded as EAGER.
- Unlisted attributes **follow their static fetch mappings** (EAGER/LAZY).
- The provider may still fetch additional state per its optimization capabilities.

Example:

```java
query.setHint("jakarta.persistence.loadgraph", graph);
```

If the mapping has an unlisted EAGER association, `loadgraph` still respects that mapping's EAGER requirement. `fetchgraph` has different semantics for unlisted attributes.

### 13.3. Comparison table

| Attribute | fetchgraph | loadgraph |
|---|---|---|
| Present in graph | EAGER per graph | EAGER per graph |
| Absent from graph, static EAGER | Treated as LAZY per fetch-graph semantics, subject to provider extra fetching | Remains EAGER per static mapping |
| Absent from graph, static LAZY | Treated as LAZY | Continues as LAZY hint |
| Guarantees provider fetches nothing outside graph? | **No** | **No** |
| Forces a single SQL JOIN? | No | No |

**Subtle point:** the standard permits the provider to load extra state. Therefore, an entity graph **expresses loading needs**, but is neither a security mechanism to hide data nor a guarantee of a fixed SQL count.

### 13.4. Can fetchgraph be used to suppress static EAGER?

Under graph semantics, unlisted attributes are treated as LAZY. Yet actual effectiveness depends on the provider, association, and deferral support. Do not write tests assuming every static EAGER association is omitted from SQL solely because you excluded it from `fetchgraph`.

When a minimal response is needed, a **DTO projection** still gives finer control over selected columns instead of forcing the provider to load a full entity and hoping all EAGER mappings are skipped.

---

## 14. Named Entity Graph

Graphs can be declared alongside entity metadata.

On `PurchaseOrder`:

```java
@NamedEntityGraph(
    name = "PurchaseOrder.details",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode("lines")
    }
)
@Entity
public class PurchaseOrder {
    // ...
}
```

Imports:

```java
import jakarta.persistence.NamedEntityGraph;
import jakarta.persistence.NamedAttributeNode;
```

Usage:

```java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.details");

Map<String, Object> hints = new HashMap<>();
hints.put("jakarta.persistence.loadgraph", graph);

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId, hints);
```

### 14.1. Why are named graphs useful?

- Gives the fetch plan a clear name such as `PurchaseOrder.details`.
- Reusable across multiple repository methods.
- Reduces repetition of attribute path strings.
- Ties fetch plans to specific use cases instead of making mappings globally EAGER.

However, if the graph is too large or misused on a list screen, it still over-fetches data. Named graphs **do not optimize automatically**.

### 14.2. Subgraphs for nested relationships

If you need to go from Order through Customer and fetch certain attributes/associations of Customer, JPA supports subgraphs.

Structural example:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<Customer> customerGraph =
    graph.addSubgraph("customer", Customer.class);

customerGraph.addAttributeNodes("fullName");
```

Requires importing `jakarta.persistence.Subgraph`. The example shows how to configure a nested graph; basic attributes like `fullName` normally default to EAGER and including them here illustrates the technique. With deeper associations, subgraphs express loading requirements at each level.

You do not need a subgraph just to request a basic field that already defaults to EAGER, unless the use case/graph semantics truly require it.

---

## 15. Spring Data JPA @EntityGraph

Spring Data JPA provides its own annotation `org.springframework.data.jpa.repository.EntityGraph` to declare fetch graphs on repository methods.

Example:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    Optional<PurchaseOrder> findWithCustomerById(Long id);
}
```

Imports:

```java
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;
```

This is a **Spring Data JPA tool**, not an `@EntityGraph` annotation in the Jakarta Persistence API. Under the hood, it leverages JPA's Entity Graph capability at the repository layer.

Another repository method needing Order and Lines:

```java
@EntityGraph(attributePaths = {"customer", "lines"})
@Query("SELECT o FROM PurchaseOrder o WHERE o.id = :id")
Optional<PurchaseOrder> findDetails(@Param("id") Long id);
```

Requires importing Spring Data's `@Query` and `@Param`. Queries must be designed to match the mapping and framework method.

### 15.1. When to choose Spring @EntityGraph over JOIN FETCH?

Choose Entity Graph when:

- You want to separate the fetch plan from the JPQL predicate.
- You have concise Spring Data query methods.
- You need to reuse named/dynamic graphs.
- You want to change loaded associations with minimal edits to business predicates.

Choose JOIN FETCH when:

- You want to express association fetching directly inside JPQL.
- You need to combine JOINs with a specific query and understand cardinality clearly.
- You want the plan easy to see in a single query string.

Neither is immune to N+1 or Cartesian explosion when a graph contains multiple collections.

---

## 16. DTO projection: you do not always need an entity graph

If a screen displays only:

```text
orderId, orderNumber, customerName
```

you can use a constructor projection:

```java
public record OrderListItem(
    Long id,
    String number,
    String customerName
) {}
```

JPQL:

```jpql
SELECT NEW demo.dto.OrderListItem(
    o.id,
    o.orderNumber,
    c.fullName
)
FROM PurchaseOrder o
JOIN o.customer c
ORDER BY o.id
```

With this projection:

- Neither `PurchaseOrder` nor `Customer` needs to be materialized as managed entities.
- `o.customer` does not need to be EAGER system-wide.
- Avoids exposing lazy proxies directly to the API.
- Can reduce both selected columns and loaded associations.

Requires a DTO class/record with a matching constructor and full Java path in `NEW`. In runnable code, define the class at `demo.dto.OrderListItem` as referenced in JPQL.

### 16.1. EAGER does not mean every query must SELECT all columns

If a query selects scalars/DTOs, the provider does not necessarily load the full entity graph just because the entity mapping has an EAGER association. Static fetch types apply in the context of **loading entities**, whereas projections select specific values.

Therefore, for multi-row list APIs, DTOs are often a better choice than debating "should every association be switched to LAZY?"

---

## 17. Lazy loading and persistence context boundaries

A lazy association can be loaded while the entity is managed and the context supports data access:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

String customerName =
    order.getCustomer().getFullName();
```

If the provider has not loaded Customer yet and a valid context/connection exists, the operation above can trigger a query.

However, after:

```java
em.close();
```

accessing an uninitialized association:

```java
order.getCustomer().getFullName();
```

may fail. In Hibernate, a common error is `LazyInitializationException`. This is a Hibernate-specific exception, not a portable JPA error name across all providers.

### 17.1. Why does LAZY not guarantee an error after close?

Because LAZY is only a hint. The provider may have loaded Customer early, or the association was accessed before closing, or caching/context handled it via an appropriate mechanism. In those cases, the field can be read.

Hence, **a test expecting a guaranteed failure after close is not a valid way to prove LAZY**. What matters is designing the use case to retrieve required data before closing the context.

### 17.2. EAGER does not guarantee the entire object graph is safe after close

If `Order.customer` is EAGER, that does not mean:

```text
Order.customer.orders[].lines[].customer...
```

is all loaded recursively. EAGER attaches to **the mapped or graph-requested attribute/association**, not "every related entity infinitely deep."

### 17.3. Sustainable approach

- Choose the fetch plan in the service/repository.
- Load the needed associations.
- Map to DTOs inside the transaction/context.
- Return DTOs to the API.
- Do not let a JSON serializer scan an unbounded graph and trigger queries.

---

## 18. Open EntityManager in View (OSIV)

In some Spring web applications, OSIV keeps the EntityManager open until the end of the request, even after the service transaction has committed.

```text
HTTP request
   |
   +-- Open EntityManager
   |
   +-- Service @Transactional
   |     query Order
   |     commit transaction
   |
   +-- Controller / JSON serialization
   |     Lazy fields may be accessed while EM is still open
   |
   +-- Close EntityManager
```

### 18.1. Why does OSIV not solve the essence of fetch plans?

A serializer may touch `orders`, `lines`, and `customer` and issue dozens of queries outside the service transaction. This hides N+1 in the presentation layer and may read time-inconsistent data.

**An open context does not mean the transaction is still open.** Nor does OSIV turn LAZY into a mandatory standard requirement.

### 18.2. Choice to consider

For stateless APIs, using DTOs and explicit fetch plans in the service is generally easier to control than relying on OSIV. Still, enabling/disabling OSIV is a framework/application decision requiring assessment of existing screens, boundaries, and where lazy loading is currently relied upon.

---

## 19. PersistenceUnitUtil.isLoaded: checking load state

JPA provides an API to ask the provider whether an entity/attribute has been loaded.

```java
PersistenceUnitUtil util =
    emf.getPersistenceUnitUtil();

boolean customerLoaded =
    util.isLoaded(order, "customer");

boolean linesLoaded =
    util.isLoaded(order, "lines");
```

Import:

```java
import jakarta.persistence.PersistenceUnitUtil;
```

You can also check the entity as a whole:

```java
boolean orderLoaded = util.isLoaded(order);
```

### 19.1. Correct interpretation

If `isLoaded(order, "lines")` is `false`, the provider indicates the attribute is not yet considered loaded under the API contract. If `true`, it is loaded according to the provider's assessment.

However, **`isLoaded` does not guarantee how many SQL statements ran**:

- It may have been loaded from the first-level cache.
- It may have used the second-level cache.
- It may have been fetch-joined.
- The provider may have loaded it early despite a LAZY mapping.
- The attribute may already have been accessed before you checked.

### 19.2. Example checking before/after access

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

PersistenceUnitUtil util =
    emf.getPersistenceUnitUtil();

System.out.println(
    "Before access: " + util.isLoaded(order, "lines"));

int count = order.getLines().size();

System.out.println(
    "After access: " + util.isLoaded(order, "lines"));
```

With a typical collection-lazy-loading provider, you may see `false` before access and `true` afterward. Yet because LAZY is a hint, the first result **could already be true** without violating JPA.

### 19.3. SQL testing still matters

`isLoaded` is suitable for inspecting JPA state, but to detect N+1 you must measure:

- Number of SQL SELECTs.
- Query duration.
- Rows returned.
- Number of association instances.
- Cache hits/misses.
- Query plans and indexes.

Do not rely on `isLoaded` alone to conclude a query is optimal.

---

## 20. How does the first-level cache affect observations?

Within a persistence context, JPA maintains an identity map. If two Orders reference the same Customer, the provider may only need a single managed `Customer` instance.

Example:

```text
Order#101.customer_id = 10
Order#102.customer_id = 10
Order#103.customer_id = 20
```

If all Orders are loaded in one context, the number of secondary queries needed for Customers does not necessarily equal three; `Customer#10` can be reused.

### 20.1. Why do N+1 tests need a clean context?

If a test previously loaded all Customers in the same EntityManager, an Order query may issue no additional SELECTs, leading learners to think the mapping has zero N+1.

To observe properly:

1. Seed data and commit.
2. Close the old EntityManager.
3. Open a fresh EntityManager.
4. Run a single use case.
5. Record SQL.
6. Repeat with the same dataset and another fetch plan.

The second-level cache, if enabled, can also affect results; understand how caching is configured and controlled in benchmarks.

---

## 21. @Basic(fetch = LAZY) and bytecode enhancement

Fetch strategies on entity associations can often rely on proxies or instrumentation. For a **basic field**, the provider may need field-access tracking to load the value only when needed.

Example:

```java
@Lob
@Basic(fetch = FetchType.LAZY)
@Column(name = "document_body")
private String documentBody;
```

When loading Document:

```java
Document document =
    em.find(Document.class, documentId);
```

The application may wish to load only `id/title`, leaving `documentBody` unloaded. Yet **LAZY on basic attributes is a hint**, with no portable guarantee that the LOB will be deferred.

### 21.1. The provider may require enhancement

In some Hibernate ORM configurations, bytecode enhancement is needed for lazy basic attributes to work as expected. Without enhancement, the provider may load the field immediately.

Do not deduce that merely adding the annotation:

```java
@Basic(fetch = FetchType.LAZY)
```

guarantees the database will not SELECT the LOB column.

### 21.2. When large fields truly matter

An alternative model:

```text
Document
  id
  title
  createdAt

DocumentContent
  document_id
  body
```

Splitting large content into a separate entity/table allows Document list queries to load less data and request content per use case. However, this introduces additional mapping/schema/transaction considerations, so choose it only when the benefit has been evaluated.

### 21.3. @OneToOne(fetch=LAZY) also has limits

Especially on the inverse side of a one-to-one relationship, the provider sometimes must determine whether the association exists and struggles with plain proxies. Some cases require bytecode enhancement for lazy loading to work optimally.

Hence, do not turn `@OneToOne(fetch=LAZY)` still issuing a SELECT into a conclusion that the provider violates the standard. LAZY is a hint; examine mapping solutions and enhancement in your provider.

---

## 22. @ElementCollection and fetching

`@ElementCollection` is used for collections of basic/embeddable values and defaults to LAZY:

```java
@ElementCollection
@CollectionTable(
    name = "customer_tags",
    joinColumns = @JoinColumn(name = "customer_id")
)
@Column(name = "tag")
private Set<String> tags = new HashSet<>();
```

When loading Customer, `tags` may remain unloaded; when code calls `customer.getTags()`, the provider can query the collection table.

If `tags` are needed for a use case:

- You can use a fetch join or entity graph per JPQL/provider support.
- You can query `tags` separately if filtering/sorting on the collection is needed.
- Do not automatically switch every `@ElementCollection` to EAGER just because one screen needs tags.

### 22.1. Large collections have distinct costs

Loading a Customer with 50,000 tags is not like loading a small association. Even if fetchable with a JOIN, SQL results can be huge. Distinguish "wanting the full collection" from "wanting the top 20 tags"—JPA collection fetching is not naturally an element-level pagination API.

---

## 23. Fetch plans when querying many root entities

Suppose the query is:

```jpql
SELECT c
FROM Customer c
ORDER BY c.id
```

If `Customer.orders` is LAZY, the provider may load only Customers first, depending on the plan.

Yet code like:

```java
for (Customer c : customers) {
    System.out.println(c.getOrders().size());
}
```

can trigger a collection SELECT for each Customer.

If the goal is just counting orders, an **aggregate query** is better:

```jpql
SELECT c.id, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id
ORDER BY c.id
```

Here there is no need to materialize `c.orders` for each Customer. The `COUNT(o)` result is `Long` per JPQL aggregate semantics.

### 23.1. Do not fetch an entire collection just to count

Instead of:

```java
customer.getOrders().size();
```

for thousands of Customers, a grouped count query can read far less data, especially with very large collections. Still, SQL plans and indexes must be measured.

### 23.2. When sums or statistics are needed

Similarly, you can use:

```jpql
SELECT c.id, SUM(o.totalAmount)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id
```

if the `PurchaseOrder` entity has a persistent attribute `totalAmount`. The example entity in section 5 did not declare this field; this is an extension of the domain for illustration. Do not load all Orders just to sum totals when the database can aggregate efficiently.

---

## 24. Is an EAGER mapping always wrong?

No. EAGER is a purposeful directive.

Situations where EAGER may be considered:

- The association is small and needed in nearly every use case.
- The entity is used only in controlled contexts, not in large graphs.
- The provider/database has been benchmarked and has an appropriate loading plan.
- A basic field must be ready for use almost always.
- A legacy system has a contract requiring related data always to be available when the entity is retrieved.

However, recognize that:

- Static EAGER applies broadly across many entity query paths.
- An association "always needed" in one use case may not be needed in another.
- EAGER can bring secondary SQL when querying batches of roots.
- EAGER does not automatically limit object graph depth to business boundaries.
- Changing EAGER to LAZY can break existing code relying on associations being ready after context close.

**Practical rule:** for systems with many endpoints, it is usually better to keep associations that can grow or are rarely needed as LAZY, and add fetch plans per use case. This is a design recommendation, not a specification mandate that every association must be LAZY.

---

## 25. Should all @ManyToOne associations be changed to LAZY?

We cannot answer "always," but recognize that `@ManyToOne` defaults to EAGER and thus risks over-fetching.

A common approach:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

and then in queries that need Customer:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.id = :orderId
```

This makes fetch behavior **explicit per use case**. Even so:

- LAZY remains a hint; providers can fetch early.
- You must ensure needed data is loaded before the context closes.
- Individual queries may need updates when screens change.
- If legacy code implicitly relies on EAGER, switching mappings requires migration/testing at service boundaries.

### 25.1. Do not use LAZY to hide N+1

Merely changing EAGER to LAZY can shift the cost from query time to serialization or loop traversal over associations. To optimize, inspect **the entire request path**.

---

## 26. EAGER, LAZY, and @Version/locking

Fetch strategy governs which data is loaded; it does not directly govern concurrency control.

If an entity has:

```java
@Version
private Long version;
```

the provider can use `version` to detect concurrent updates. However:

- EAGER does not automatically add optimistic locks to associations.
- LAZY does not automatically keep data fresh.
- Entities managed in a long-lived context can hold stale state regardless of fetch type.
- `refresh()` requests reloading state; it also does not replace transaction isolation or conflict handling.

A query fetch-joining Customer does not "lock" the entire object graph without an appropriate lock mode. Do not treat a fetch plan as a transaction-locking mechanism.

---

## 27. EAGER, LAZY, and caching

The first-level cache belongs to the persistence context; the second-level cache can be configured by the provider to reuse entity state across contexts.

When observing:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);
```

SQL counts may differ if:

- Order/Customer is already managed in the context.
- The second-level cache holds the data.
- Query cache or batch fetching is enabled.
- The query uses an entity graph.
- The SQL provider uses a JOIN or secondary SELECTs.

`FetchType` does not define exact cache policies. A LAZY association can be resolved from cache on access; an EAGER association may emit no SQL if already in the context/cache.

### 27.1. SQL count is not the only metric

A huge JOIN query loading 100,000 rows can perform worse than 10 small well-indexed queries. Conversely, N+1 over a network can also introduce severe latency.

Measure:

- SQL query count.
- Rows/bytes returned.
- Time spent in database and network.
- Persistence context memory retention.
- Actual endpoint latency.
- Cache hit rate.
- Result-set correctness.

**Do not optimize around a single N+1 count while ignoring row counts and business requirements.**

---

## 28. Batch fetching and subselect fetching

Some providers, especially Hibernate, offer batch-fetching options to reduce N+1 when many LAZY associations are accessed.

Hibernate-specific example:

```java
@BatchSize(size = 32)
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

`@BatchSize` belongs to `org.hibernate.annotations`, **not standard Jakarta Persistence annotations**.

A provider can turn multiple individual SELECTs into SELECTs handling batches of IDs:

```sql
SELECT ...
FROM purchase_orders
WHERE customer_id IN (?, ?, ?, ...);
```

Hibernate also offers other fetch modes such as subselect fetching, but these are **implementation-specific optimizations**. When portability is required, clearly separate:

- **JPA standard:** `FetchType`, JPQL `JOIN FETCH`, Entity Graph, `PersistenceUnitUtil`.
- **Provider extensions:** Hibernate `@BatchSize`, `@Fetch`, bytecode enhancement options, batch/subselect configurations.

Do not use provider-specific APIs and call them "JPA guarantees."

---

## 29. How to read SQL to understand a fetch plan

### 29.1. Scenario A: EAGER to-one via JOIN

```text
JPQL query: SELECT o FROM PurchaseOrder o

SQL:
  SELECT ... FROM purchase_orders o
  JOIN customers c ON ...
```

The Customer association is loaded in the same SQL under one plan.

### 29.2. Scenario B: EAGER to-one via separate SELECTs

```text
JPQL query: SELECT o FROM PurchaseOrder o

SQL:
  SELECT ... FROM purchase_orders
  SELECT ... FROM customers WHERE id=?
  SELECT ... FROM customers WHERE id=?
  ...
```

The association can still satisfy the EAGER requirement but with multiple round-trips.

### 29.3. Scenario C: LAZY collection

```text
SELECT o FROM PurchaseOrder o
    |
    +-- SELECT purchase_orders

Later:
  order.getLines().size()
    |
    +-- SELECT order_lines WHERE order_id=?
```

This is how lazy collections are typically implemented, though the provider has the right to load early despite LAZY.

### 29.4. Scenario D: Collection JOIN FETCH

```text
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines

SQL:
  SELECT ...
  FROM purchase_orders o
  LEFT JOIN order_lines l ON l.order_id = o.id
```

The JPQL statement requests fetching the association; SQL row counts can grow with the number of Lines.

### 29.5. What to record when experimenting

| Information | Why is it needed? |
|---|---|
| JPQL query | Know the actual query path |
| Entity mappings | Know static EAGER/LAZY |
| Entity Graph/hints | Know the dynamic fetch plan |
| Sample data | Count root and child rows |
| Is context clean? | First-level cache affects SQL |
| Second-level cache | Can hide queries |
| SQL statements | Identify JOINs, secondary SELECTs, batching |
| Rows returned | Identify JOIN explosion |
| Loaded-state | Check `isLoaded` |
| Endpoint latency | Measure real impact |

Do not deduce performance solely from annotations or a small SQL snapshot without sufficient data volume.

---

## 30. Lab A — Checking fetch defaults

1. Create `Customer`, `PurchaseOrder`, and `OrderLine` as in the example.
2. Check `@ManyToOne` when `fetch` is **omitted**.
3. Check `@OneToMany` when `fetch` is omitted.
4. Write out the default table for `@OneToOne`, `@ManyToMany`, `@ElementCollection`, and `@Basic`.
5. Explain why default EAGER and LAZY have different guarantee levels.
6. Do not replace the standard definition with observed SQL counts.

## 31. Lab B — EAGER does not require JOIN

1. Seed 50 Orders belonging to 10 Customers.
2. In a test mapping, leave `@ManyToOne` at its EAGER default.
3. Open a new EntityManager and run `SELECT o FROM PurchaseOrder o`.
4. Enable SQL logging.
5. Note whether Customer is loaded via JOIN, separate SELECTs, or batch.
6. Record the number of distinct Customers and secondary SELECTs.
7. If only one SQL appears, explain why that **does not mean** every provider must JOIN.
8. If multiple SQLs appear, explain why EAGER can still be spec-compliant.

## 32. Lab C — LAZY is not an absolute constraint

1. Change `PurchaseOrder.customer` to `fetch=LAZY`.
2. Create a new EntityManager.
3. Load an Order.
4. Call `emf.getPersistenceUnitUtil().isLoaded(order, "customer")`.
5. Observe the SQL log before accessing Customer.
6. Access `order.getCustomer().getFullName()`.
7. Check `isLoaded` again.
8. Explain what it means if the provider loaded it early right from the start.
9. Do not write a portable assertion requiring initial `isLoaded` to be false.

## 33. Lab D — Distinguishing JOIN and JOIN FETCH

Run two queries:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.fullName LIKE :prefix
```

and:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.orderNumber LIKE :prefix
```

1. Record column names and loaded associations.
2. Compare the SQL.
3. Check `isLoaded(order, "customer")`.
4. Explain why a filtering JOIN does not equate to FETCH.
5. Do not place Customer conditions using non-portable fetch-join alias syntax; use an appropriate separate query if needed.
6. Align business results before comparing performance since the two WHERE clauses filter different attributes.

## 34. Lab E — Fetch-joining a collection

1. Create an Order with 10 Lines.
2. Use `LEFT JOIN FETCH o.lines`.
3. Record the SQL row count.
4. Compare with the number of root entities returned.
5. Use `DISTINCT` in JPQL.
6. Observe how SQL DISTINCT and deduplication behave on the provider.
7. Try two collections to see row multiplication risk, but do not use that in production.
8. Explain why fetch-joining a large collection is not always optimal.

## 35. Lab F — Entity Graph

1. Create a dynamic graph containing `customer`.
2. Use `jakarta.persistence.fetchgraph` with `em.find`.
3. Check whether Customer and Lines are loaded.
4. Use `jakarta.persistence.loadgraph` with the same graph.
5. Add another static EAGER association in a test model.
6. Compare **unspecified attributes** semantics between `fetchgraph` and `loadgraph`.
7. Inspect actual SQL and note that the provider is permitted to fetch extra state.
8. Create a named graph `PurchaseOrder.details` with `customer` and `lines`.
9. Retrieve the named graph with `em.getEntityGraph`.
10. Explain when entity graphs are easier to maintain than JOIN FETCH.

## 36. Lab G — Pagination and collection fetch

1. Seed 100 Orders, each with 5–20 Lines.
2. Query `LEFT JOIN FETCH o.lines`.
3. Apply `setFirstResult(0)` and `setMaxResults(20)`.
4. Record warnings/logs or provider behavior; do not treat them as portable.
5. Apply the two-step strategy: query 20 IDs, then fetch Lines by IDs.
6. Sort the results to match the ID page order.
7. Compare SQL row counts and execution time.
8. Discuss when DTO projections or batch fetching are better.

## 37. Lab H — Closing the EntityManager

1. Create an Order with Customer and Lines.
2. Load the Order in a new EM with LAZY mappings.
3. Check loaded state before closing.
4. Close the EntityManager.
5. Attempt to access an unloaded association in a Hibernate environment.
6. Observe `LazyInitializationException` if thrown.
7. Repeat using JOIN FETCH or an entity graph to load needed data before closing.
8. Map to a DTO inside a transaction and read the DTO after closing.
9. Explain why EAGER on one association does not mean every nested association is loaded.

## 38. Lab I — @Basic LAZY

1. Create a Document entity with `title` and `@Lob` `body`.
2. Add `@Basic(fetch=LAZY)` on `body`.
3. Inspect SQL during `find` and when reading `body`.
4. Test with different provider/enhancement configurations if available.
5. Explain why LAZY on a basic field is not a standard guarantee that the LOB column is omitted from the initial SELECT.
6. Compare with splitting `DocumentContent` separately for use-case-based loading.

## 39. Fetch plan decision checklist

| Question | Guidance |
|---|---|
| In how many use cases is the association used? | Do not enable EAGER just because one screen needs it |
| Is the association to-one or to-many? | Weigh size and cardinality |
| What is the current default? | To-one EAGER, to-many LAZY |
| Is a full entity needed? | If not, consider a DTO |
| Querying lists of hundreds of roots? | Watch for N+1 and join explosion |
| Accessing associations after context closes? | Load beforehand or use a DTO |
| Is there a large collection? | Avoid indiscriminate fetch joins |
| Is pagination involved? | Avoid uncontrolled collection fetch joins |
| Fetching multiple collections at once? | Beware Cartesian multiplication |
| Using an entity graph? | Choose `fetchgraph`/`loadgraph` with right semantics |
| Large `@Basic` LAZY field? | Check enhancement/provider support |
| Is OSIV enabled? | SQL may run in view/serializer |
| Using caching/batch fetching? | SQL counts depend on configuration |
| Measuring SQL and rows? | Do not guess from annotations |
| Tested on real provider/database? | Spec does not prescribe exact SQL strategy |
| Locking/concurrency requirements? | Fetching does not replace locking |
| Sharing entities across threads? | EntityManager must not be used concurrently arbitrarily |

---

## 40. Common misconceptions

### 40.1. "EAGER always JOINs"

Wrong. EAGER only requests eager fetching; the provider may use secondary SELECTs, JOINs, or another strategy.

### 40.2. "LAZY must remain unloaded until the getter is called"

Wrong at the specification guarantee level: LAZY is a **hint**, and providers are allowed to load early.

### 40.3. "Just make everything EAGER and N+1 disappears"

Wrong. EAGER to-one can use secondary SELECTs, causing N+1. EAGER to-many can load far too much data.

### 40.4. "Just make everything LAZY and it will be fast"

Not necessarily. If a use case loops through all children, LAZY can produce N+1 queries.

### 40.5. "JOIN in JPQL is automatically JOIN FETCH"

Wrong. Regular JOIN serves querying/filtering; JOIN FETCH requests loading the association.

### 40.6. "Collection JOIN FETCH always works cleanly with pagination"

No. One root has many child rows; LIMIT/OFFSET may no longer apply at the right granularity, and providers may paginate in memory.

### 40.7. "fetchgraph guarantees no extra fields are fetched"

Wrong. Providers are permitted to load additional state even when not requested by the graph.

### 40.8. "loadgraph ignores static EAGER"

Wrong. Unspecified attributes in `loadgraph` continue to follow the static mapping.

### 40.9. "@Basic(fetch=LAZY) definitely defers LOBs"

Not portable; providers may need bytecode enhancement and are permitted to fetch early.

### 40.10. "EAGER means the whole graph is loaded"

Wrong. EAGER applies to specifically mapped or requested attributes, not recursively fetching every nested association.

### 40.11. "EAGER/LAZY decides cascade"

No. Fetch strategy and lifecycle cascading are two independent concerns.

### 40.12. "EAGER guarantees the transaction stays active after the service returns"

No. Fetch plans do not extend transactions or contexts.

### 40.13. "OSIV is the optimal solution for lazy loading"

Not necessarily. OSIV can mask N+1 and allow SQL in views outside service transactions. Explicit DTOs/fetch plans are often easier to control.

### 40.14. "isLoaded false is the sole measure of performance"

No. `isLoaded` only reports provider load state; it does not reflect rows, latency, or query plans.

### 40.15. "One SELECT is always faster than multiple SELECTs"

Not always true. A huge JOIN with hundreds of thousands of rows can cost more than a small batch plan. Measure the workload.

### 40.16. "Changing static fetch from EAGER to LAZY does not affect APIs"

It can break code accessing associations outside the context. Test service/serialization boundaries, not just compilation.

---

## 41. Review questions

1. According to the JPA standard, is EAGER a requirement or a hint?
2. Is LAZY a requirement or a hint?
3. Is a provider allowed to eagerly fetch an association marked `fetch=LAZY`?
4. Does EAGER force using an SQL JOIN?
5. Why can EAGER produce N+1?
6. Why can LAZY produce N+1?
7. Does `@ManyToOne` default to EAGER or LAZY?
8. Does `@OneToOne` default to EAGER or LAZY?
9. Does `@OneToMany` default to EAGER or LAZY?
10. Does `@ManyToMany` default to EAGER or LAZY?
11. Does `@ElementCollection` default to EAGER or LAZY?
12. Does `@Basic` default to EAGER or LAZY?
13. Why might LAZY on a basic field require bytecode enhancement?
14. Why can inverse `@OneToOne(fetch=LAZY)` be difficult to implement optimally?
15. How do JOIN and JOIN FETCH differ in JPQL?
16. When should `LEFT JOIN FETCH` be used instead of `JOIN FETCH`?
17. Why does a to-many fetch join increase SQL row counts?
18. Does `DISTINCT` eliminate JOIN cost?
19. Why does paginating over a collection fetch join run into problems?
20. How does the two-step strategy (IDs first, then fetch associations) work?
21. What is an Entity Graph and where is it used?
22. Under what semantics does `fetchgraph` handle unspecified attributes?
23. Under what semantics does `loadgraph` handle unspecified attributes?
24. Is a provider permitted to fetch state outside an entity graph?
25. When should a DTO projection be used instead of loading entities?
26. Why are DTOs often suitable for large lists?
27. What does `PersistenceUnitUtil.isLoaded` tell you and what does it not tell you?
28. Why can a context that already loaded Customer hide an N+1 issue?
29. How does the second-level cache affect benchmarks?
30. Is Hibernate `@BatchSize` a standard JPA annotation?
31. Does OSIV extend the service transaction until the end of the request?
32. Why can accessing LAZY after close cause errors?
33. If a LAZY association was loaded early, can accessing it after close succeed?
34. Does EAGER lock entities or guarantee the freshest data?
35. When can an EAGER static mapping be an intentional choice?
36. Why should you not switch every association to EAGER by default?
37. Why must static fetch plans be supplemented with per-use-case plans?
38. With a Customer having 10,000 Orders, should you fetch-join all of them just to display the Customer's name?
39. If you only want to count Orders, should you use LAZY collection iteration or a COUNT query?
40. What metrics should be tracked when optimizing a fetch plan?

---

## 42. End-of-lesson summary table

| Question | Short answer |
|---|---|
| **What does EAGER mean?** | Provider is required to fetch the attribute/association early |
| **What does LAZY mean?** | Provider is hinted to defer, yet may fetch early |
| **Does EAGER equal JOIN?** | No |
| **Does LAZY guarantee no initial SELECT?** | No |
| **Does EAGER eliminate N+1?** | No |
| **Does LAZY eliminate N+1?** | No |
| **Default for @ManyToOne/@OneToOne?** | EAGER |
| **Default for @OneToMany/@ManyToMany?** | LAZY |
| **Default for @ElementCollection?** | LAZY |
| **Default for @Basic?** | EAGER |
| **Want to fetch an association for a query?** | JPQL JOIN FETCH or Entity Graph |
| **Only want a few columns?** | DTO/scalar projection |
| **fetchgraph?** | Graph nodes EAGER, unspecified LAZY per semantics, provider may fetch more |
| **loadgraph?** | Graph nodes EAGER, unspecified per static mapping |
| **Want to know if attribute is loaded?** | `PersistenceUnitUtil.isLoaded` |
| **Want to detect N+1?** | SQL logs/metrics on real workloads |
| **Pagination + to-many collection?** | Be cautious with JOIN FETCH; consider two-step |
| **Lazy loading after close?** | May fail if not loaded yet |
| **Does FetchType replace transactions?** | No |
| **Does FetchType replace cascade?** | No |
| **Hibernate batch/subselect?** | Provider-specific optimizations, not JPA guarantees |

### Summary diagram

```text
                       ENTITY MAPPING
                            |
                  +---------+---------+
                  |                   |
               EAGER                 LAZY
                  |                   |
         Requires early load    Hint to defer
                  |                   |
          Does not force JOIN   May load early
                  |                   |
                  +---------+---------+
                            |
                     QUERY USE CASE
                            |
                 +----------+----------+
                 |          |          |
             JOIN FETCH  EntityGraph  DTO query
                 |          |          |
                 +----------+----------+
                            |
                      PROVIDER SQL
                            |
                 JOIN / SELECT / BATCH
                            |
                  MEASURE SQL, ROWS, TIME
                            |
                 CONTEXT / TRANSACTION
```

**End-of-lesson principle:** within the **Jakarta Persistence standard**, **EAGER is a requirement to load early**, while **LAZY is only a hint to defer** that the provider is allowed to follow as capable. Neither value dictates the number of SQL statements nor mandates a JOIN. A sound fetch plan must rest on the **actual access paths of the use case**: use sensible static mappings, intentionally pick `JOIN FETCH`, Entity Graphs, or DTOs, control collection sizes/pagination, and verify via actual SQL rather than deducing absolutes from annotations.
