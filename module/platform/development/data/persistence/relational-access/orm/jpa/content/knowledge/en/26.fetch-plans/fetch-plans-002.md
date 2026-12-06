# Default Fetch Values for Each Relationship Type in the JPA Specification

When mapping relationships between entities in **Jakarta Persistence (JPA)**, an important question is: **If `fetch` is not declared, will related data be loaded immediately or only when needed?** The answer is not the same across `@ManyToOne`, `@OneToOne`, `@OneToMany`, and `@ManyToMany`.

These are the default values defined by the JPA specification:

| Relationship annotation | Default `fetch` value | Meaning at the JPA contract level |
| --- | --- | --- |
| `@ManyToOne` | **`FetchType.EAGER`** | The related entity must be fetched using the provider's eager loading strategy, unless an effective fetch plan changes the requirement under its rules. |
| `@OneToOne` | **`FetchType.EAGER`** | Single-valued relationships default to eager loading. |
| `@OneToMany` | **`FetchType.LAZY`** | Collection relationships default to deferred loading; `LAZY` is a hint to the provider. |
| `@ManyToMany` | **`FetchType.LAZY`** | Many-to-many collections default to deferred loading; `LAZY` is a hint to the provider. |

Two sentences to remember right away:

> **Single-valued relationships** `@ManyToOne` and `@OneToOne` default to **EAGER**. **Collection-valued relationships** `@OneToMany` and `@ManyToMany` default to **LAZY**.

> **EAGER does not mean SQL JOIN. LAZY is not a promise that the provider will never load data early.** These are requirements/hints for the entity fetch plan, not fixed SQL syntax.

This lesson explains the standard defaults, contract semantics, SQL and performance impacts, how to override fetch plans per use case, avoiding N+1, `LazyInitializationException`, pagination limits, and hands-on usage with `JOIN FETCH`, entity graphs, Criteria API, DTO projections, and Spring Data JPA.

## 1. What is a fetch plan?

An entity typically links to many other entities. For example, an order has a customer, a shipment address, order lines, and classification tags:

```text
                           PurchaseOrder
                           /     |      \
                          /      |       \
                    Customer  Shipment   OrderLine (many)
                                          |
                                        Product

                    PurchaseOrder ---- Tag (many-to-many)
```

Suppose the application calls:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 100L);
```

The question is not only "can we retrieve PurchaseOrder?" but also:

- Should the order's `Customer` be loaded immediately?
- Should `Shipment` be loaded right away or not?
- Should all `OrderLine`s be loaded when only the order code is needed?
- Should all `Tag`s of the order be loaded?
- If an order line links to `Product`, should `Product` also be loaded?
- If the entity is read via a different JPQL query, does the strategy change?

A **fetch plan** describes which associations or attributes are loaded with an entity and to what extent. It can be formed from:

1. **Static fetch metadata** on the entity: `@ManyToOne(fetch = ...)`, `@OneToMany(fetch = ...)`, and the like.
2. **Query-level fetch requirements**: e.g., `JOIN FETCH` in JPQL or Criteria.
3. **Entity graphs**: `fetchgraph` or `loadgraph`.
4. **Provider configuration and strategies**: batch loading, secondary SELECTs, caching, bytecode enhancement, and proprietary optimizations.
5. **Persistence context and cache state**: whether the related entity is already managed or loaded.

The fetch plan affects **when and how much data is supplied to the Java entity graph**. The concrete SQL plan—JOIN, separate SELECT, batch query—is an execution decision made by the provider/database.

### 1.1. Two kinds of load directives

`FetchType` in JPA has two values:

```java
public enum FetchType {
    LAZY,
    EAGER
}
```

Meaning:

- **`EAGER`**: requires the provider to retrieve the data eagerly according to the effective fetch contract.
- **`LAZY`**: hints that the provider may defer loading the data until it is accessed; the provider is still permitted to load it earlier.

This is an **important asymmetry** in the specification: `LAZY` is a *hint*, whereas `EAGER` is a *requirement* in the static mapping context. Therefore, you should not write default tests expecting "LAZY is always unloaded when `find` returns" across all providers, though you can design code relying on eager constraints defined by a fetch plan.

### 1.2. Fetch type does not guarantee SQL count

Two providers can both satisfy a mapping:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

yet generate different loading patterns:

**Approach A — SQL JOIN:**

```sql
SELECT o.id, o.customer_id, c.id, c.name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = ?;
```

**Approach B — two SELECTs:**

```sql
SELECT o.id, o.customer_id
FROM purchase_orders o
WHERE o.id = ?;

SELECT c.id, c.name
FROM customers c
WHERE c.id = ?;
```

Both can satisfy the **eager association** requirement if, when the entity is handed to the application, the relationship has been loaded per contract. Whether the SQL uses `JOIN` or not is a separate matter.

## 2. Standard default table for the four relationship types

This is the core table; distinguish it clearly from performance recommendations:

| Relationship type | Java-side cardinality | Default `fetch()` in annotation | Can it be explicitly overridden? |
| --- | --- | --- | --- |
| `@ManyToOne` | Single target entity | `FetchType.EAGER` | Yes: `fetch = FetchType.LAZY` |
| `@OneToOne` | Single target entity | `FetchType.EAGER` | Yes: `fetch = FetchType.LAZY` |
| `@OneToMany` | Collection of target entities | `FetchType.LAZY` | Yes: `fetch = FetchType.EAGER` |
| `@ManyToMany` | Collection of target entities | `FetchType.LAZY` | Yes: `fetch = FetchType.EAGER` |

Example explicitly writing the default values **without changing annotation behavior**:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;

@OneToOne(fetch = FetchType.EAGER)
private Shipment shipment;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;

@ManyToMany(fetch = FetchType.LAZY)
private Set<Tag> tags;
```

Equivalent in **static `fetch` value** to:

```java
@ManyToOne
private Customer customer;

@OneToOne
private Shipment shipment;

@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@ManyToMany
private Set<Tag> tags;
```

Do not confuse "JPA defaults" with "defaults of a project using Hibernate." Providers may have their own optimizations, but the **annotation** defaults are still defined by the specification.

### 2.1. Why is it often misremembered?

Many best-practice guides recommend **explicitly configuring LAZY for `@ManyToOne` and `@OneToOne`** to avoid loading unnecessary data. That is a **design recommendation**, not a description of the standard default.

For example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

is an explicit choice, **different** from:

```java
@ManyToOne
private Customer customer; // Default is EAGER.
```

If an exam asks "What does the JPA specification default to?", the answer must come from the annotation specification, not from project conventions.

## 3. @ManyToOne defaults to EAGER

Many-to-one relationships usually appear on the side holding the foreign key:

```java
@Entity
public class PurchaseOrder {

    @ManyToOne
    @JoinColumn(name = "customer_id")
    private Customer customer;
}
```

Omitting `fetch` makes:

```java
@ManyToOne(fetch = FetchType.EAGER)
```

the equivalent value.

### 3.1. Meaning of MANY_TO_ONE

Multiple PurchaseOrders can reference the same Customer:

```text
PurchaseOrder#101 ----+
PurchaseOrder#102 ----+--> Customer#10
PurchaseOrder#103 ----+
```

When reading a PurchaseOrder, default metadata requires the Customer association to be loaded eagerly. It does **not** say that:

- Customer must be returned as columns in the same SQL row.
- The provider may generate strictly one SQL SELECT.
- Every other association of Customer must also be loaded recursively forever.
- All relationships in the object graph must become eager transitively.

### 3.2. Why can EAGER cause N+1?

Suppose the application queries 100 orders:

```jpql
SELECT o
FROM PurchaseOrder o
ORDER BY o.id
```

If `o.customer` is EAGER, the provider must ensure the related Customer is present per the fetch plan. One possible strategy is:

```text
1 SELECT to fetch 100 PurchaseOrders
+ multiple SELECTs to fetch the related Customers
= risk of N+1 or 1 + number of distinct Customers
```

If many orders share the same customer, the first-level cache, second-level cache, or batching can reduce secondary queries. **However, default EAGER does not mean N+1 is eliminated.** It can even force the provider to load Customers that the screen does not use.

### 3.3. Explicitly choosing LAZY when appropriate

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

This configuration asks to defer loading Customer. When the application accesses `order.getCustomer().getName()`, the provider can run an extra query if Customer is not yet loaded.

**However, `LAZY` is only a hint**, and behavior based on proxies/bytecode enhancement can vary across providers/mappings. Do not treat "the Java field is currently a proxy" as an absolute guarantee from the specification.

### 3.4. optional does not decide fetch

```java
@ManyToOne(optional = false)
```

is different from:

```java
@ManyToOne(fetch = FetchType.LAZY)
```

- `optional = false` describes a mandatory association at the mapping level.
- `fetch = LAZY` describes the fetch plan.
- `@JoinColumn(nullable = false)` describes the foreign-key column in schema/mapping.

All three serve separate purposes. A `@ManyToOne(optional = false)` **still defaults to EAGER** if `fetch` is omitted.

## 4. @OneToOne defaults to EAGER

A one-to-one relationship can represent a user's profile, an order's invoice, or an order's shipment.

```java
@Entity
public class PurchaseOrder {

    @OneToOne(mappedBy = "order")
    private Shipment shipment;
}
```

Omitting `fetch` is equivalent to:

```java
@OneToOne(
    mappedBy = "order",
    fetch = FetchType.EAGER
)
private Shipment shipment;
```

### 4.1. Foreign-key side vs. mappedBy side

Bidirectional example:

```java
@Entity
public class Shipment {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", unique = true)
    private PurchaseOrder order;
}
```

`Shipment.order` is the owning side of the link because it holds the FK `order_id`. `PurchaseOrder.shipment` is the inverse side because it has `mappedBy = "order"`.

**The owning side of the mapping is not what decides the default fetch.** Both `@OneToOne` associations default to EAGER if unspecified, regardless of which side holds the foreign key.

### 4.2. Why can LAZY on OneToOne be harder than ManyToOne?

When the foreign key `shipment.order_id` resides in the Shipment table, from a PurchaseOrder the provider may **not know whether a Shipment exists** without querying the `shipments` table. With an optional/inverse-side association, some providers or mappings may need a SELECT to determine nullability, or use bytecode enhancement to defer better.

Therefore:

```java
@OneToOne(
    mappedBy = "order",
    fetch = FetchType.LAZY
)
private Shipment shipment;
```

is a valid LAZY request at the annotation level, but it **does not guarantee** every provider will avoid querying Shipment when loading PurchaseOrder. Check your provider/version and consider enhancement techniques when this case is a performance hotspot.

### 4.3. @MapsId or shared primary key

With a `@OneToOne` model using `@MapsId`, the dependent entity shares its primary key with the owner. Knowing the related ID can be convenient for certain loading strategies, yet **the default fetch value remains EAGER for `@OneToOne`**.

Do not equate "shared primary key gives the provider identity information" with "JPA automatically switches fetch to LAZY."

## 5. @OneToMany defaults to LAZY

A one-to-many relationship typically represents a collection of elements:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

The default fetch value is:

```java
@OneToMany(
    mappedBy = "order",
    fetch = FetchType.LAZY
)
```

An order can have 0, 1, or thousands of lines. If reading an order automatically loaded all lines every time, the number of rows sent over the network and Java objects created could grow sharply.

### 5.1. Accessing the collection can trigger a query

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

// Depending on load state and provider strategy:
List<OrderLine> lines = order.getLines();
int size = lines.size();

for (OrderLine line : lines) {
    System.out.println(line.getQuantity());
}
```

The provider can defer `lines` data until the application uses the collection. **Calling the getter does not always trigger a SELECT immediately**; some providers return a persistent collection wrapper and initialize it later when needed. Provider-specific optimizations may exist for counting or partial access without loading everything.

What holds according to the specification is that `LAZY` is a **hint**. Exactly "which line of code runs the SQL" must be observed on the provider.

### 5.2. An empty collection is not null

An order with no lines can have an empty collection:

```java
order.getLines().isEmpty(); // true if there are no lines
```

Do not check:

```java
if (order.getLines() == null) { ... }
```

to determine "the order has no lines yet." The collection initialized on the entity with `new ArrayList<>()` serves the Java model; empty persistent data means **no linked elements**, not a "null single-valued association" condition.

### 5.3. Switching to EAGER requires caution

```java
@OneToMany(
    mappedBy = "order",
    fetch = FetchType.EAGER
)
private List<OrderLine> lines;
```

This mapping requests loading `lines` eagerly for every PurchaseOrder load under the static fetch plan. If business logic typically shows only an order list with ID/status, EAGER can incur heavy cost with no benefit.

Instead of turning on EAGER globally, usually keep it LAZY and request loading in **queries that actually use the order lines**.

## 6. @ManyToMany defaults to LAZY

For example, an order links to many tags, and a tag can appear on many orders:

```java
@ManyToMany
@JoinTable(
    name = "order_tags",
    joinColumns = @JoinColumn(name = "order_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
```

The default fetch value is `LAZY`.

### 6.1. Why can many-to-many relationships become very large?

From Order to Tag you go through a **join table**, and from Tag there are other Orders:

```text
Order#100 ---- tag: sale ---- Order#101
    |                         |
    +------ tag: autumn ------+
```

If all many-to-many associations were EAGER, the data graph could grow huge or loop across many levels. Defaulting to LAZY helps defer loading the collection until needed.

### 6.2. Do not turn on EAGER to fix lazy errors outside transactions

A common error:

```text
Cannot initialize lazy collection ...
```

The author changes it to:

```java
@ManyToMany(fetch = FetchType.EAGER)
```

and sees the screen stop throwing for the moment. Now, however, the entire application pays the cost of loading tags in use cases that do not need them. A better design is usually **purposeful loading inside a service transaction**, or returning DTOs from an appropriate query.

### 6.3. Fetch is unrelated to cascade

```java
@ManyToMany(fetch = FetchType.LAZY)
```

does not mean the link automatically cascades PERSIST/MERGE/REMOVE, and:

```java
@ManyToMany(cascade = CascadeType.PERSIST)
```

does not mean it becomes EAGER. Fetch and cascade are two independent configuration groups.

## 7. Complete model: Order, Customer, Shipment, Line, Tag

To observe the effects of all four relationship types, we use a consistent model. The classes below belong to package `com.example.orders`, use `jakarta.persistence.*`, and reside in separate Java files if implemented.

### 7.1. Customer entity

```java
package com.example.orders;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String displayName;

    protected Customer() {}

    public Customer(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
}
```

### 7.2. PurchaseOrder entity

```java
package com.example.orders;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 20)
    private String status;

    @Column(name = "ordered_at", nullable = false)
    private LocalDateTime orderedAt;

    // JPA default: EAGER.
    @ManyToOne(optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    // JPA default: EAGER.
    @OneToOne(mappedBy = "order")
    private Shipment shipment;

    // JPA default: LAZY.
    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    // JPA default: LAZY.
    @ManyToMany
    @JoinTable(
        name = "order_tags",
        joinColumns = @JoinColumn(name = "order_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    private Set<Tag> tags = new HashSet<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getStatus() { return status; }
    public LocalDateTime getOrderedAt() { return orderedAt; }
    public Customer getCustomer() { return customer; }
    public Shipment getShipment() { return shipment; }
    public List<OrderLine> getLines() { return lines; }
    public Set<Tag> getTags() { return tags; }
}
```

The "default" comments reflect **annotation defaults when constructing the static fetch plan**. A query with `JOIN FETCH` or an entity graph can supplement or adjust fetch requirements for a specific query execution.

### 7.3. Shipment entity

```java
package com.example.orders;

import jakarta.persistence.*;

@Entity
@Table(name = "shipments")
public class Shipment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 100)
    private String trackingCode;

    @OneToOne(optional = false)
    @JoinColumn(
        name = "order_id",
        nullable = false,
        unique = true
    )
    private PurchaseOrder order;

    protected Shipment() {}

    public Long getId() { return id; }
    public String getTrackingCode() { return trackingCode; }
    public PurchaseOrder getOrder() { return order; }
}
```

`Shipment.order` is also `@OneToOne`, so it **defaults to EAGER**. Both directions being EAGER can make the graph/loading operations complex; the provider manages entity identity to avoid creating infinite Java objects, yet the SELECT count and loading paths still need to be measured.

### 7.4. OrderLine entity

```java
package com.example.orders;

import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}
```

Here, **`fetch = LAZY`** is intentionally declared on both `@ManyToOne` associations. This illustrates that a project can **override the EAGER default** as a performance decision, while the specification default remains unchanged.

### 7.5. Product and Tag entities

```java
package com.example.orders;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private String name;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
```

```java
package com.example.orders;

import jakarta.persistence.*;

@Entity
@Table(name = "tags")
public class Tag {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String code;

    protected Tag() {}

    public Long getId() { return id; }
    public String getCode() { return code; }
}
```

### 7.6. Illustrative relational schema

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE tags (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    code VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE shipments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE,
    tracking_code VARCHAR(100) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE order_tags (
    order_id BIGINT NOT NULL,
    tag_id BIGINT NOT NULL,
    PRIMARY KEY (order_id, tag_id),
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    FOREIGN KEY (tag_id) REFERENCES tags(id)
);
```

The examples use SQL table/column names. JPQL uses **Java entity and property names**, not these table/column names.

## 8. What happens when EntityManager.find() is called?

Suppose `PurchaseOrder#100` exists with one Customer, one Shipment, three OrderLines, and two Tags.

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);
```

According to the **static fetch metadata** of the example entity:

| Association | Default fetch | Expectation at fetch-plan level |
| --- | --- | --- |
| `order.customer` | EAGER | Customer must be loaded eagerly per plan. |
| `order.shipment` | EAGER | Shipment must be loaded eagerly per plan. |
| `order.lines` | LAZY | Lines may be deferred until accessed. |
| `order.tags` | LAZY | Tags may be deferred until accessed. |

You can visualize it as:

```text
find(PurchaseOrder#100)
    |
    +-- order base fields
    |
    +-- customer    [EAGER per annotation]
    |
    +-- shipment    [EAGER per annotation]
    |
    +-- lines       [LAZY hint]
    |
    +-- tags        [LAZY hint]
```

This describes the **loading scope per metadata**, not an SQL diagram. The provider can handle Customer and Shipment with JOINs, separate SELECTs, or another strategy.

### 8.1. Why can't we predict the exact number of queries?

Suppose `Customer#10` is already managed in the EntityManager before `find` is called:

```java
Customer customer = em.find(Customer.class, 10L);
PurchaseOrder order = em.find(PurchaseOrder.class, 100L);
```

The provider can reuse the Customer already present in the persistence context. If Customer is not yet managed, the provider may need to load it. Second-level cache, entity graphs, previous queries, and batch configuration also affect this.

**An EAGER mapping does not mean "always one extra SELECT,"** and a LAZY mapping does not mean "always issues a new SELECT when accessed." The data may already be in the cache/context.

### 8.2. LAZY does not promise safe getters outside a transaction

If the entity is detached and the collection has not been initialized yet, accessing data that requires lazy loading can fail because there is no longer an available persistence context.

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 100L);

em.close();

// If lines have not been loaded, accessing them may fail.
int count = order.getLines().size();
```

In Hibernate, a provider-specific exception such as `LazyInitializationException` is commonly encountered. The JPA specification does not require every provider to use that exact exception name.

The solution is not to switch all associations to EAGER by default, but to **determine the data needed before ending the unit of work**.

## 9. JPQL SELECT queries and EAGER defaults

A common false assumption is:

> "I only wrote `SELECT o FROM PurchaseOrder o`, so surely only data from the `orders` table is loaded."

If `o.customer` and `o.shipment` default to EAGER, the provider is obligated to handle those associations according to the effective fetch plan even when JPQL does not mention `JOIN FETCH`.

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
```

The result is the `PurchaseOrder` entity plus any associations required by the fetch plan. Developers should not take "JPQL does not mention Customer" as proof that Customer is not loaded.

### 9.1. N+1 from EAGER associations

An implementation might generate:

```sql
SELECT o.id, o.customer_id, o.status, o.ordered_at
FROM purchase_orders o
WHERE o.status = ?;

-- Subsequent queries, if needed:
SELECT c.* FROM customers c WHERE c.id = ?;
SELECT s.* FROM shipments s WHERE s.order_id = ?;
```

Repeating supplementary SELECTs across many orders can lead to poor performance. The exact query plan varies by provider, but the **risk** is real.

### 9.2. Do not use global EAGER to guarantee no N+1

An entity with many EAGER relationships can:

- Issue many secondary SELECTs.
- Generate JOINs on unneeded tables.
- Increase row counts and transmitted data size.
- Initialize large graphs, consuming memory.
- Make latency hard to control when mappings change.

If a screen needs an order list and customer names, design the query **for that screen** instead of switching every association to EAGER.

## 10. Why does regular JOIN differ from JOIN FETCH?

A query may JOIN Customer to **filter**:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.displayName LIKE :namePattern
```

Regular `JOIN` participates in **conditions, projections, and result sets**. It does not itself mean "initialize the association for the returned entities."

With `@ManyToOne` defaulting to EAGER, Customer will still need to be handled per the fetch plan, but because of the fetch requirement, not solely because the query has a `JOIN`.

Conversely:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.status = :status
```

`JOIN FETCH` requests loading Customer as part of the query.

### 10.1. Comparison table

| Construct | Role |
| --- | --- |
| `JOIN o.customer c` | Joins Customer so the query can filter/select on `c`. |
| `LEFT JOIN o.lines l` | Joins order lines, keeping orders without lines. |
| `JOIN FETCH o.customer` | Requests fetching Customer via fetch join. |
| `LEFT JOIN FETCH o.lines` | Requests fetching the `lines` collection and keeping orders without lines. |
| `WHERE o.customer.id = :id` | Filters by association; does not itself decide the SQL fetch plan. |

**JOIN FETCH** is a tool for designing the fetch plan of **a single query**. It is usually much better than changing an annotation to EAGER across the entire entity, because only the places that need the data pay the loading cost.

### 10.2. FETCH JOIN does not guarantee strictly one SQL statement in all complex cases

Normally a fetch join is rendered by the provider as an SQL JOIN. However, large fetch plans, inheritance, other associations, caching, and provider limitations can still trigger extra SQL. Do not treat `JOIN FETCH` as a promise that every property across the entire graph is resolved in a single round-trip.

## 11. Loading collections on demand with LEFT JOIN FETCH

Suppose the order detail page needs all OrderLines:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

Reason for choosing `LEFT JOIN`: an order without lines must still be returned.

Java:

```java
List<PurchaseOrder> rows = em.createQuery(
        "SELECT DISTINCT o " +
        "FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines " +
        "WHERE o.id = :id",
        PurchaseOrder.class
    )
    .setParameter("id", 100L)
    .getResultList();

PurchaseOrder order =
    rows.isEmpty() ? null : rows.get(0);
```

Per the query, `lines` are fetched in this read, even though the static `@OneToMany` mapping is LAZY.

### 11.1. Why consider DISTINCT?

An order with three lines can produce three SQL rows in the join:

```text
order_id | line_id
---------+--------
100      | 1001
100      | 1002
100      | 1003
```

The persistence context holds only one managed identity for Order#100, yet how many occurrences appear in the result list depends on semantics/version/provider and `DISTINCT`.

`SELECT DISTINCT o` expresses the intent to return each root entity once. Some Hibernate versions automatically deduplicate entities from collection fetch joins during materialization, but you should not turn one provider's behavior into a general SQL rule.

### 11.2. A LAZY mapping can still be fetched eagerly in a query

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

and:

```jpql
LEFT JOIN FETCH o.lines
```

do not contradict each other:

- The annotation says the **static default** should defer.
- The query says **for this specific execution**, `lines` must be loaded.

This is a core principle of use-case-driven fetch plans.

## 12. When JOIN FETCH causes data explosion

If an order has:

- 20 OrderLines.
- 15 Tags.

and a query fetch-joins both collections simultaneously:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.tags
WHERE o.id = :id
```

the SQL can produce approximately:

```text
20 lines × 15 tags = 300 joined rows
```

for a single order.

If there are 100 similar orders, data transfer and duplicate-processing costs can be huge. Furthermore, providers may restrict certain multi-collection fetch-join shapes. For instance, certain Hibernate configurations concurrently fetching multiple bags can raise `MultipleBagFetchException`—which is a **provider-specific limitation**, not a standard JPA error name.

### 12.1. Alternative strategies

You can:

1. Fetch the most essential collection.
2. Load the remaining collection via a separate query using the root IDs.
3. Use DTO projections when the UI does not need a managed entity graph.
4. Consider provider batch fetching/subselect fetching.
5. Design endpoints separating summary and detail data.

Do not solve N+1 by adding `JOIN FETCH` to every association without considering the **row product**.

## 13. Pagination and collection fetch joins

Suppose you need a page of 20 orders:

```java
List<PurchaseOrder> page = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "ORDER BY o.orderedAt DESC, o.id DESC",
        PurchaseOrder.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

When fetching a collection via JOIN:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.orderedAt DESC, o.id DESC
```

each order can span multiple SQL rows. If LIMIT/OFFSET is placed on the joined SQL rows, we are not guaranteed to get **20 root orders with all their lines**. The provider may have to paginate in memory, log a warning, or enforce other limits.

### 13.1. Paginate roots first, fetch afterward

Two-step pattern:

**Step 1: Fetch IDs for the page of orders**

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.orderedAt DESC, o.id DESC
```

Apply `setFirstResult/setMaxResults` to the ID query.

**Step 2: Fetch lines for the orders on the page**

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

Notes:

- If `ids` is empty, return an empty result instead of assuming `IN ()` is portable.
- The step-2 query does not implicitly preserve the ID order from step 1; re-sort when needed.
- Under concurrency, the two steps may observe different snapshots without suitable transactions/isolation.
- With large ID lists, watch bind-parameter/database limits.

This approach is generally more reliable than fetching collections first and paginating roots afterward.

## 14. Entity graph: changing the fetch plan per use case

JPA supports **entity graphs** to express which associations should be loaded when executing a query or `find`.

Suppose the application wants to read PurchaseOrder along with Customer and Lines, without wanting the whole application to fetch lines by default.

An entity graph:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer", "lines");
```

Applied to `find`:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.loadgraph",
    graph
);

PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L, hints);
```

The snippet needs imports for `jakarta.persistence.EntityGraph` and `java.util.Map`; it assumes Jakarta Persistence using the `jakarta.persistence.*` hint namespace.

### 14.1. Difference between loadgraph and fetchgraph

Two common standard hints:

- **`jakarta.persistence.loadgraph`**: attributes present in the graph are requested to be loaded; attributes absent from the graph continue to follow static fetch metadata.
- **`jakarta.persistence.fetchgraph`**: attributes present in the graph are requested to be loaded; absent attributes are treated according to the fetch graph's LAZY default.

Placed in the context of an Order with:

```text
customer  = static EAGER
shipment  = static EAGER
lines     = static LAZY
tags      = static LAZY
```

Suppose the graph lists only `lines`.

| Association | `loadgraph(lines)` | `fetchgraph(lines)` per specification semantics |
| --- | --- | --- |
| `lines` | EAGER per graph | EAGER per graph |
| `customer` | Follows static EAGER | Treated as LAZY if unspecified |
| `shipment` | Follows static EAGER | Treated as LAZY if unspecified |
| `tags` | Follows static LAZY | Treated as LAZY if unspecified |

**Distinguish between the fetch graph request and the minimum execution result.** The specification allows providers to fetch more state beyond what the graph requests, so `fetchgraph` is not an absolute guarantee that omitted associations will remain unloaded. In addition, a provider's actual capabilities may have limitations, especially with static `EAGER` mappings or LAZY on inverse `@OneToOne`; verify with the version in use.

### 14.2. When to use a graph instead of JOIN FETCH?

Entity graphs are useful when:

- You want JPQL to primarily describe **conditions and projections**, keeping the fetch plan as a separate configuration.
- You need to reuse a fetch plan across multiple queries.
- You want to describe multi-level associations using subgraphs.
- You use `EntityManager.find(..., properties)` or repositories that support entity graphs.

JOIN FETCH is useful when you want to express fetching right inside a specific query and clearly see the requested associations.

The two tools do not necessarily produce the same SQL/performance across all providers.

### 14.3. Multi-level subgraphs

Suppose you need to load Order, Lines, and each Line's Product:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");
```

Apply the graph to an appropriate query to request:

```text
PurchaseOrder
    |
    +-- lines
          |
          +-- product
```

This is a graph-based load request, **not a claim that every provider will produce strictly one three-table SQL JOIN**. The SQL plan must be measured.

## 15. @NamedEntityGraph and configuration reuse

You can declare a graph on the entity:

```java
@NamedEntityGraph(
    name = "PurchaseOrder.withLines",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode("lines")
    }
)
@Entity
public class PurchaseOrder {
    // Mapping fields as in the previous example.
}
```

The snippet above illustrates the annotation portion; in real code `@NamedEntityGraph` must be placed on the same `PurchaseOrder` entity class without defining two classes with the same name.

Retrieve the graph:

```java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.withLines");
```

Attach the hint to a query:

```java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.id = :id",
    PurchaseOrder.class
);

query.setHint("jakarta.persistence.loadgraph", graph);
query.setParameter("id", 100L);

PurchaseOrder order =
    query.getResultStream().findFirst().orElse(null);
```

The advantage is that the graph name can express a specific use case. However, overly broad graphs can still produce unnecessary data/SQL.

## 16. Fetch plans with the Criteria API

The Criteria API provides `fetch` to declare a fetch join on a path.

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> o =
    cq.from(PurchaseOrder.class);

o.fetch("customer", JoinType.INNER);
o.fetch("lines", JoinType.LEFT);

cq.select(o)
  .distinct(true)
  .where(cb.equal(o.get("id"), 100L));

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

The snippet needs imports from `jakarta.persistence.criteria.*`.

Here:

- `fetch("customer", JoinType.INNER)` requests fetching Customer.
- `fetch("lines", JoinType.LEFT)` requests fetching Lines while keeping Orders without Lines.
- `distinct(true)` expresses the desire not to duplicate root entities.

### 16.1. join() vs. fetch()

In the Criteria API:

```java
Join<PurchaseOrder, Customer> c =
    o.join("customer", JoinType.INNER);
```

is used to **filter/select** on Customer.

Whereas:

```java
o.fetch("customer", JoinType.INNER);
```

is used to **request loading the association**.

Do not assume regular `join()` equates to `fetch()`. If the query only needs to filter by customer name, `join()` is the right tool. If you need to keep using Customer after loading orders, choose an appropriate fetch plan.

## 17. DTO projection: avoiding loading an entity graph when only a few fields are needed

An order listing screen may only need:

- Order ID.
- Customer name.
- Order status.
- Creation timestamp.

There is no need to load all OrderLines, Tags, or Shipments.

### 17.1. Using constructor expressions

Suppose the DTO is:

```java
package com.example.orders.dto;

import java.time.LocalDateTime;

public record OrderListItem(
    Long id,
    String customerName,
    String status,
    LocalDateTime orderedAt
) {}
```

JPQL:

```jpql
SELECT new com.example.orders.dto.OrderListItem(
    o.id,
    c.displayName,
    o.status,
    o.orderedAt
)
FROM PurchaseOrder o
JOIN o.customer c
ORDER BY o.orderedAt DESC, o.id DESC
```

The query returns a **DTO scalar projection**, without requiring the provider to return a full managed PurchaseOrder just to display those fields.

### 17.2. When is a DTO better suited than a fetch join?

- Long lists where each row only needs a few columns.
- Read-only APIs with no need to modify entities.
- Wanting to avoid lazy loading during response serialization.
- No need for the persistence context to track the returned objects.
- Wanting exact control over the data returned to clients.

If the use case needs to edit OrderLines or perform domain operations on the aggregate, managed entities with a suitable fetch plan may make more sense. There is no single right approach for every operation.

## 18. N+1: a problem more important than just memorizing EAGER/LAZY

An N+1 example with LAZY:

```java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    )
    .getResultList();

for (PurchaseOrder o : orders) {
    System.out.println(o.getLines().size());
}
```

If `lines` are not loaded and the provider loads the collection for each Order individually, we can encounter:

```text
1 SELECT fetching the list of Orders
N SELECTs to load lines for each Order
```

However, N+1 **can also happen with EAGER** when the provider uses secondary SELECTs to satisfy default single-valued relationships.

Hence the statement "just switch everything to LAZY and N+1 disappears" is wrong. LAZY can avoid loading unused data, yet if code loops and accesses it across N entities, it can still generate N extra queries.

### 18.1. Ways to reduce N+1

1. **DTO projection:** if only certain fields are needed, do not load the graph.
2. **JOIN FETCH:** request loading the association in suitable queries.
3. **Entity graph:** describe the fetch plan per use case.
4. **Batch fetching:** the provider can group multiple association loads into fewer queries.
5. **Subselect fetching:** some providers support optimizing collection loads after the root query.
6. **Two-step queries:** fetch IDs per page, then load needed associations.

Mechanisms such as `@BatchSize` (Hibernate) or `@Fetch(FetchMode.SUBSELECT)` are **provider-specific**, not JPA's default `fetch()`. When using them, clearly document the provider dependency.

### 18.2. Do not optimize by guesswork

Suppose an endpoint previously ran 31 SQL queries and after adding a fetch graph runs only 2. That is a measurable result in that environment.

However, do not deduce that the same annotation will generate exactly 2 SQL statements across every database/provider. Monitor actual query counts, execution time, row counts, heap allocation, and latency.

## 19. LAZY outside the persistence context and transaction boundaries

This is a common application issue.

Example:

```java
public PurchaseOrder loadOrder(Long id) {
    EntityManager em = factory.createEntityManager();
    try {
        return em.find(PurchaseOrder.class, id);
    } finally {
        em.close();
    }
}
```

Afterward:

```java
PurchaseOrder order = service.loadOrder(100L);
int count = order.getLines().size();
```

Because `lines` is LAZY and the EntityManager is closed, the application may have no way to initialize the collection. With Hibernate, this usually throws `LazyInitializationException`.

### 19.1. Solution in the service layer

If the API needs `lines`:

```java
@Transactional(readOnly = true)
public OrderDetails getDetails(Long id) {
    // Load Order + lines using an explicit fetch plan.
    // Map to DTO inside the transaction.
    // Return DTO containing the required fields.
}
```

The snippet above is a design sketch; `OrderDetails` and mapping logic must be defined in the application. The main point: **identify and load required data before leaving the transaction/persistence context**, then return a stable DTO.

### 19.2. @Transactional does not turn LAZY into EAGER

A `@Transactional` method maintains the transaction/persistence context scope per configuration, but it does not turn every association into EAGER and does not prevent N+1 on its own.

If a loop inside a transaction calls `getLines()` for 100 orders, N+1 can still occur. Transactions solve **access lifetime**, whereas fetch plans solve **loading cost**.

### 19.3. Open Session in View is not a fetch plan solution

Some Spring/Hibernate applications enable the Open Session in View pattern to keep the persistence context open through HTTP response rendering/serialization. Lazy loading can then happen in the view layer.

However, letting serialization trigger SQL typically causes:

- Unpredictable query counts.
- N+1 appearing in places not obvious in the service.
- Difficulty controlling relational data accidentally serialized.
- Difficulty measuring transaction boundaries and runtime failures.

Do not rely solely on Open Session in View instead of designing DTOs/fetch plans per use case.

## 20. Fetch types outside the four associations

To avoid the misconception that "all JPA attributes default to LAZY," distinguish other mappings as well.

| Annotation | Default fetch | Notes |
| --- | --- | --- |
| `@Basic` | **EAGER** | For basic attributes such as String, numbers; LAZY can be declared but is also a hint. |
| `@ElementCollection` | **LAZY** | For collections of basic or embeddable values, not direct entity associations. |
| `@ManyToOne` | **EAGER** | Single-valued relationship to an entity. |
| `@OneToOne` | **EAGER** | Single-valued relationship to an entity. |
| `@OneToMany` | **LAZY** | Entity collection. |
| `@ManyToMany` | **LAZY** | Entity collection via join table or corresponding mapping. |

### 20.1. @Basic(fetch = LAZY)

```java
@Basic(fetch = FetchType.LAZY)
@Lob
private byte[] documentData;
```

Here LAZY may require an enhancement mechanism to truly defer loading a basic field. The annotation **does not guarantee** the provider automatically splits LOB data into a later SELECT.

Conversely, without declaring `@Basic(fetch = ...)`, basic fields default to EAGER.

### 20.2. @ElementCollection

```java
@ElementCollection
@CollectionTable(
    name = "order_notes",
    joinColumns = @JoinColumn(name = "order_id")
)
@Column(name = "note")
private List<String> notes;
```

`@ElementCollection` defaults to LAZY, similar to multi-valued associations in needing deferred collection loading; however, its elements are **values**, not entities with independent identity.

Do not confuse `@ElementCollection(fetch=LAZY)` with `@OneToMany(fetch=LAZY)` regarding element lifecycle semantics.

### 20.3. @Embedded

`@Embedded` represents an embeddable value object and has no `fetch` attribute like the four associations above. Fields inside the embeddable can contain basic state or relationship mappings with their own loading rules.

Do not mechanically say "`@Embedded` defaults to EAGER/LAZY like `@ManyToOne`"; examine the mapping of each attribute.

## 21. Do defaults depend on optional, cascade, or mappedBy?

No. These attributes are independent of `fetch`.

For example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

**Still defaults to LAZY.**

Similarly:

```java
@ManyToOne(
    optional = false,
    cascade = CascadeType.PERSIST
)
private Customer customer;
```

**Still defaults to EAGER.**

Comparison table:

| Annotation attribute | What it controls | Does it change the default fetch value? |
| --- | --- | --- |
| `fetch` | Fetch plan | This is the attribute that controls fetch. |
| `cascade` | Propagation of PERSIST/MERGE/REMOVE/... | No. |
| `orphanRemoval` | Handling children detached from a dependent relationship | No. |
| `optional` | Whether a single-valued association can be null | No. |
| `mappedBy` | Inverse side of a bidirectional association | No. |
| `@JoinColumn` | How the FK and column constraints map | No. |
| `@OrderBy` | Ordering of collection results | No. |
| `@OrderColumn` | Column storing List index position | No. |

An annotation can configure multiple attributes, which does not mean one attribute's value implicitly alters another attribute's default.

## 22. FetchType.LAZY is not ordinary Java lazy loading

A Java field:

```java
private List<OrderLine> lines = new ArrayList<>();
```

is initialized with `new ArrayList<>()`, yet when JPA loads the entity, the provider can replace/manage it with an appropriate persistent collection wrapper/proxy.

Key points:

- **The Java entity** may hold an uninitialized wrapper.
- **The database** may hold many rows for the association.
- **The persistence context** tracks the entity and managed collections.
- **The provider** decides when to issue additional queries, potentially based on caching or enhancement.

Do not treat the implementation class name of a proxy as a portable contract. For example, `PersistentBag` or `HibernateProxy` are Hibernate internals, not required JPA types.

### 22.1. getReference() is not a new default fetch strategy

`EntityManager.getReference(EntityClass.class, id)` can create a reference to an entity without immediately loading its entire state depending on provider mechanics.

However, it **does not alter the defaults of `@ManyToOne` or `@OneToMany` in annotations**. It is an API for obtaining an entity reference, distinct from designing fetch plans for queries.

### 22.2. A proxy does not mean the relationship is loaded

A proxy object can represent the target entity without having loaded that entity's fields yet. Conversely, a provider may use bytecode enhancement instead of a separate proxy class.

When inspecting with a debugger, invoking `toString()`, `equals()`, or a getter can accidentally trigger lazy initialization. Do not use "how the debugger displays the object" as the sole measure of fetch semantics.

## 23. Using PersistenceUnitUtil to observe load state

JPA provides a standard API:

```java
PersistenceUnitUtil util =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil();
```

Example:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);

boolean loadedEntity = util.isLoaded(order);
boolean linesLoaded = util.isLoaded(order, "lines");
boolean tagsLoaded = util.isLoaded(order, "tags");
boolean customerLoaded = util.isLoaded(order, "customer");
```

Requires importing `jakarta.persistence.PersistenceUnitUtil`.

`isLoaded(entity, "propertyName")` checks whether an attribute is considered loaded according to the JPA API.

### 23.1. A single check does not guarantee long-term configuration

For example, `linesLoaded` may be true even though `@OneToMany` defaults to LAZY if:

- The entity was loaded earlier with JOIN FETCH/entity graph.
- The provider proactively initialized the collection.
- Earlier code already accessed the collection.
- Data/cache/provider has a specific loading strategy.

Thus **default LAZY does not equate to `isLoaded` always being false**.

### 23.2. Targeted testing

To verify a fetch plan in a specific environment, you can create a new EntityManager, load data in a read transaction, inspect `PersistenceUnitUtil`, and observe SQL.

However, avoid concluding:

```java
assertFalse(util.isLoaded(order, "lines"));
```

is an absolute portable requirement of the specification for LAZY associations. Because LAZY is a hint, providers can load early.

When building applications, tests should typically focus on **business behavior and measured SQL/performance bounds on the provider** rather than turning an internal proxy detail into a standard JPA rule.

## 24. Fetch plans with native SQL queries

If you use:

```java
List<PurchaseOrder> orders = em.createNativeQuery(
    "SELECT * FROM purchase_orders WHERE status = ?",
    PurchaseOrder.class
).setParameter(1, "PAID").getResultList();
```

native SQL speaks directly to tables/columns, yet the resulting entities still have JPA mappings and may still be subject to association fetch requirements depending on the provider/fetch plan.

Do not infer from the root SQL statement that the provider **definitely will not load extra Customer/Shipment data**. How EAGER is fulfilled via native queries may differ from `find()` or JPQL.

At the same time, a manual SQL JOIN does not necessarily tell the provider that an association has been fully fetched unless result mappings/query contracts are properly constructed. If a specific projection is needed, map scalars/DTOs instead of trying to hydrate an entity graph from SQL missing required columns.

### 24.1. Native queries do not cancel lazy rules outside context

A managed entity produced by a native query can still contain LAZY associations. After the EntityManager closes, accessing an uninitialized association can fail just like with other entity queries.

## 25. Spring Data JPA: defaults and @EntityGraph

Spring Data JPA operates on top of a JPA provider. It **does not change the default fetch values of the four relationship annotations** merely because `JpaRepository` is used.

Suppose the repository is:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

If `PurchaseOrder.customer` omits `fetch`, it still defaults to EAGER; `PurchaseOrder.lines` still defaults to LAZY.

### 25.1. Using @EntityGraph per method

Detail-page example:

```java
import java.util.Optional;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer", "lines"})
    Optional<PurchaseOrder> findDetailedById(Long id);
}
```

This illustrates a Spring Data repository method and graph request by attribute names. The method name `findDetailedById` must be parsed properly by Spring Data against the entity model/query lookup of the project's version; to be even more explicit, you can declare `@Query("SELECT o FROM PurchaseOrder o WHERE o.id = :id")` and bind `@Param` accordingly.

An example with explicit JPQL:

```java
@EntityGraph(attributePaths = {"customer", "lines"})
@Query("SELECT o FROM PurchaseOrder o WHERE o.id = :id")
Optional<PurchaseOrder> findDetails(@Param("id") Long id);
```

Additional imports:

```java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
```

### 25.2. FetchGraph and LoadGraph in Spring Data

Spring Data JPA `@EntityGraph` lets you choose the graph type corresponding to JPA fetch/load graphs. When a project needs different behavior between "only attributes in the graph" and "graph plus static EAGER," verify the exact `EntityGraphType.FETCH` or `LOAD` configuration the method uses.

Do not claim `@EntityGraph` always loads **strictly and only** the listed fields. The provider can load extra state and other eager associations depending on graph semantics/provider.

### 25.3. @Transactional(readOnly = true) is not a fetch plan

`@Transactional(readOnly = true)` usually denotes a read transaction and may enable framework/provider optimizations, yet it does not make:

```java
@OneToMany
private List<OrderLine> lines;
```

automatically switch from LAZY to EAGER. Loading `lines` still follows the query graph and how it is accessed within the persistence context.

## 26. Fetch graphs do not replace access control and security

A query with a broad fetch graph can pull in sensitive data:

```text
User -> Roles -> Permissions
Order -> Customer -> Addresses
Invoice -> PaymentDetails
```

If DTO/serialization automatically outputs every fetched field to JSON, the application risks exposing unnecessary data.

A fetch plan is an access optimization/organization tool, **not** an authorization mechanism.

Ensure that:

- The caller is authorized to view the root entity and related data.
- Queries filter by tenant/ownership when required.
- DTOs contain only fields the API is allowed to return.
- You avoid directly serializing managed graphs with bidirectional relationships, which easily cause cycles or oversized payloads.
- Clients are not allowed to pass arbitrary unwhitelisted graph/path strings.

## 27. Choosing a fetch policy when designing a system

Specification defaults provide a starting point, **not necessarily the optimum for every domain**.

An effective organization approach:

1. Identify which associations are used frequently and which can grow large.
2. Explicitly declare `fetch` on important relationships so code is easy to read.
3. For `@ManyToOne`/`@OneToOne`, consider LAZY when not every use case needs the target entity and the provider supports it well.
4. For `@OneToMany`/`@ManyToMany`, usually keep LAZY to avoid unintended large collection loads.
5. Use query-specific fetching (`JOIN FETCH`/entity graph) when the service truly needs associations.
6. Use DTOs when reading reports/lists that only need a few columns.
7. Observe actual SQL and performance before doing provider-specific optimizations.

### 27.1. Matrix by use case

| Use case | Data actually needed | Suggested approach |
| --- | --- | --- |
| List of 100 orders: ID, status, customer name | A few scalar fields | DTO projection with JOIN Customer |
| Details of an order and each line | Order + Lines, possibly Product | Controlled JOIN FETCH/entity graph |
| Order edit page | Managed Order and business associations being edited | Transactional fetch plan, avoid excess graph |
| Monthly total revenue report | Aggregates/scalars | JPQL/native aggregate, do not fetch entity graph |
| Batch order status update | IDs and update criteria | Business bulk DML, do not load collections needlessly |
| Exporting tags of an order | Tag projection | Separate Tags query or fetch appropriate collection |
| Transaction viewing an Order's Shipment | Order + Shipment | Fetch join/graph for this association |
| Mobile API needing only line count | COUNT aggregate | Do not fetch all lines just to get size |

Do not choose `EAGER` simply because one specific endpoint needs that data; consider whether **every** endpoint loading the root entity needs it.

### 27.2. When might EAGER be reasonable?

EAGER can fit a small association that is always needed in every context loading the entity and whose measured cost is acceptable.

However, the "always needed" condition must be checked across real use cases. An entity may be loaded in many situations:

- Displaying lists.
- Fetching a single detail.
- Batch processing.
- Validation.
- Existence checks.
- Executing business rules.

EAGER in a static mapping affects **many loading paths**, not only the code where you just added the annotation.

## 28. Common mistakes and misconceptions

### 28.1. "@ManyToOne defaults to LAZY"

Wrong per the specification. It defaults to **EAGER**. If you want LAZY, write:

```java
@ManyToOne(fetch = FetchType.LAZY)
```

### 28.2. "@OneToOne defaults to LAZY because there is only one object"

Wrong. `@OneToOne` defaults to **EAGER**. Cardinality of one vs. many does not intuitively dictate the fetch value.

### 28.3. "@OneToMany defaults to EAGER because the parent owns the children"

Wrong. `@OneToMany` defaults to **LAZY**. Ownership of lifecycle/cascade/orphanRemoval does not automatically change fetch.

### 28.4. "@ManyToMany defaults to EAGER because there is a join table"

Wrong. It defaults to **LAZY**. A join table is simply how the relationship is mapped.

### 28.5. "EAGER = SQL JOIN"

Wrong. Providers can use secondary SELECTs, batching, or caching. EAGER is a state-loading requirement, not fixed SQL syntax.

### 28.6. "LAZY = strictly never loaded early"

Wrong. `LAZY` is a hint. Providers are allowed to fetch earlier per the specification.

### 28.7. "LAZY guarantees no N+1"

Wrong. N+1 can appear when accessing a lazy collection inside a loop over many root entities.

### 28.8. "EAGER eliminates all N+1"

Wrong. Secondary SELECTs used to satisfy eager associations can also create N+1.

### 28.9. "@Transactional will fetch every association"

Wrong. A transaction provides an appropriate execution scope; the fetch plan still must be designed.

### 28.10. "JOIN o.lines l will make order.getLines() always initialized"

Do not assume this. `JOIN` generally serves filtering/selection; to fetch the association, use `JOIN FETCH` or a graph.

### 28.11. "Collection FETCH JOIN does not affect row counts"

Wrong. One-to-many can generate multiple SQL rows for the same root entity and increase cost.

### 28.12. "FETCH JOINing two collections is always better than one"

Wrong. There is a risk of row multiplication and provider restrictions.

### 28.13. "Using collection fetch join with LIMIT/OFFSET always paginates the exact number of roots"

Wrong. Roots can repeat across multiple SQL rows, forcing the provider to paginate in memory or apply other restrictions.

### 28.14. "CascadeType.ALL makes an association EAGER"

Wrong. Cascade manages lifecycle operations; fetch manages loading plans.

### 28.15. "optional = false automatically switches EAGER to LAZY"

Wrong. `optional` is metadata about mandatory nature, not fetch.

### 28.16. "Once LAZY is configured, no need to check the provider"

Wrong. Especially with inverse optional `@OneToOne` and basic lazy attributes, deferral effectiveness can depend on bytecode enhancement/provider.

### 28.17. "EntityGraph only fetches strictly the listed fields"

Not strictly guaranteed. A fetch graph describes the minimum requested set/attribute treatment; the provider can fetch additional state.

### 28.18. "isLoaded(..., 'lines') == true proves @OneToMany defaults to EAGER"

Wrong. A LAZY collection could still have been fetched by a query/graph, cache, or provider.

### 28.19. "DTO projection is always identical to entity SELECT"

Wrong. A DTO only retrieves the values selected by the projection; it is not a full managed entity graph.

### 28.20. "Spring Data JPA changes default FetchType automatically"

Wrong. Spring Data builds on JPA mappings/providers; the four annotation defaults do not change.

### 28.21. "Switch every relationship to EAGER to avoid JSON serialization errors"

Dangerous. Can produce large graphs, N+1, sensitive data exposure, and bidirectional cycles. Use DTOs and explicit fetch plans instead.

### 28.22. "Fetching an entity means all its relationships are fetched transitively"

No. Each association has its own fetch metadata/graph. Fetching a Customer does not imply fetching all of Customer's Orders, Addresses, and Roles.

## 29. Practice example 1: identifying annotation defaults

Given the class:

```java
@Entity
public class Department {

    @ManyToOne
    private Company company;

    @OneToOne
    private DepartmentSettings settings;

    @OneToMany(mappedBy = "department")
    private List<Employee> employees;

    @ManyToMany
    private Set<Project> projects;
}
```

**Question:** Which relationships are EAGER and which are LAZY per the specification if `fetch` is omitted?

**Answer:**

| Field | Mapping | Default |
| --- | --- | --- |
| `company` | `@ManyToOne` | EAGER |
| `settings` | `@OneToOne` | EAGER |
| `employees` | `@OneToMany` | LAZY |
| `projects` | `@ManyToMany` | LAZY |

Field names and business semantics do not alter the default table.

## 30. Practice example 2: choosing FetchType for a list page

An endpoint:

```text
GET /api/orders
```

returns only:

```json
[
  {"id": 101, "status": "PAID", "customerName": "An"},
  {"id": 102, "status": "DRAFT", "customerName": "Binh"}
]
```

**Problem:** Should `@OneToMany(fetch = EAGER)` be placed on `lines`?

**Explanation:** No. The API does not use `lines`. A DTO query:

```jpql
SELECT new com.example.orders.dto.OrderListItem(
    o.id, c.displayName, o.status, o.orderedAt
)
FROM PurchaseOrder o
JOIN o.customer c
```

fetches only the fields actually needed, avoiding fetching the collection.

## 31. Practice example 3: detail page needing lines

Endpoint:

```text
GET /api/orders/101
```

needs all order lines. Mapping remains:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

**JPQL solution:**

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

**Graph solution:** create an entity graph containing `lines` and apply it to `find/query`.

No need to change the static mapping to EAGER across every use case.

## 32. Practice example 4: single-valued relationships do not have to stay EAGER

Suppose Invoice has:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

**Question:** Does this violate the specification because `@ManyToOne` defaults to EAGER?

**Answer:** No. The default applies only when omitted. The annotation allows the author to **explicitly choose LAZY**. The provider is permitted to load earlier since LAZY is a hint, yet the declaration is valid.

## 33. Practice example 5: finding the root cause of 101 SQL queries

An endpoint reads 100 orders and loops calling:

```java
for (PurchaseOrder o : orders) {
    for (OrderLine line : o.getLines()) {
        // Display details.
    }
}
```

**Question:** Why can there be 101 SELECTs even though `@OneToMany` defaults to LAZY?

**Explanation:** One SELECT fetches 100 orders, and then each order triggers loading its own collection. LAZY defers loading; it does not automatically batch queries together. Use fetch joins/graphs/batch loading/detail queries per use case and measure actual SQL counts.

## 34. Practice example 6: checking EAGER and SQL counts

A `@ManyToOne` defaults to EAGER. A query fetches 50 Orders with 50 distinct Customers.

**Question:** Is there guaranteed to be only one SQL JOIN?

**Answer:** No. The provider can use a JOIN or multiple SELECTs. To know what actually happens, measure the SQL. EAGER describes a load requirement, not an algorithm.

## 35. Practice example 7: LEFT JOIN FETCH and childless orders

Query:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.lines
WHERE o.id = :id
```

If an order has no lines, an inner join may **fail to return the order**.

**Fix if you want to keep orders without lines:**

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

Choose the join type according to business meaning; `JOIN FETCH` does not implicitly become `LEFT JOIN`.

## 36. Practice example 8: inverse one-to-one relationship

A User has a Profile, with the FK in Profile. In User:

```java
@OneToOne(mappedBy = "user", fetch = FetchType.LAZY)
private Profile profile;
```

**Question:** Is the provider guaranteed not to query Profile when loading User?

**Answer:** No. LAZY is a hint; with an optional inverse `@OneToOne`, the provider may need to check whether Profile exists or require enhancement to defer effectively. Check the provider/version.

## 37. Practice example 9: root pagination and fetching lines

Query:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.orderedAt DESC
```

has `setMaxResults(20)` applied.

**Question:** Are we guaranteed to receive 20 full orders with lines from an SQL `LIMIT 20`?

**Answer:** No. Each root can produce multiple rows. Consider paging IDs first, then fetching the Orders on the page and re-sorting.

## 38. Practice example 10: comparing @ElementCollection and @ManyToOne

Class:

```java
@ElementCollection
private List<String> labels;

@ManyToOne
private Category category;
```

**Answer:** `labels` defaults to LAZY due to `@ElementCollection`; `category` defaults to EAGER due to `@ManyToOne`. The Java `List` vs. entity reference reflects two different mappings.

## 39. Practice example 11: fetchgraph and loadgraph

Static mapping:

```text
customer: EAGER
shipment: EAGER
lines: LAZY
tags: LAZY
```

Graph lists only `lines`.

**Question:** What is the semantic difference when applying `loadgraph` vs. `fetchgraph`?

**Answer:** `loadgraph` requires `lines` to be loaded and keeps static fetch behavior for the other fields. `fetchgraph` requires `lines`, and fields omitted from the graph are treated as LAZY per graph semantics; the provider may still load extra state so those fields are not guaranteed to be unloaded.

## 40. Practice example 12: after closing the EntityManager

A service loads Order with LAZY lines and closes the EntityManager; the controller calls `getLines().size()`.

**Question:** What is the sustainable fix?

**Answer:** Inside the service with an active persistence context, use a fetch plan to load `lines` or query the needed DTO, then return the constructed data. Do not switch all relationships to EAGER just to avoid lazy exceptions outside transactions.

## 41. Practice example 13: @Basic and @OneToMany

Entity:

```java
@Basic
private String title;

@OneToMany(mappedBy = "article")
private List<Comment> comments;
```

**Question:** What are the default fetches?

**Answer:** `title` is EAGER per `@Basic`, `comments` is LAZY per `@OneToMany`. These are two different mapping types.

## 42. Practice example 14: mapping fetch and cascade

Entity:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

**Question:** Does `lines` get switched to EAGER?

**Answer:** No. The default fetch remains LAZY. `CascadeType.ALL` concerns lifecycle propagation; `orphanRemoval` concerns handling children removed from the owning relationship.

## 43. Self-check questions

**1. What is the default value of `@ManyToOne.fetch`?**

`FetchType.EAGER`.

**2. What is the default value of `@OneToOne.fetch`?**

`FetchType.EAGER`.

**3. What is the default value of `@OneToMany.fetch`?**

`FetchType.LAZY`.

**4. What is the default value of `@ManyToMany.fetch`?**

`FetchType.LAZY`.

**5. Is `FetchType.LAZY` a mandatory deferral requirement or a hint?**

It is a hint: the provider is permitted to retrieve the data earlier.

**6. Does `FetchType.EAGER` force using an SQL JOIN?**

No. The provider can use an SQL JOIN, secondary SELECT, or another strategy to fulfill the load requirement.

**7. What fetch value does a `@ManyToOne(optional = false)` without `fetch` have?**

EAGER.

**8. What fetch value does a `@OneToMany(cascade = ALL)` without `fetch` have?**

LAZY.

**9. What does `@ElementCollection` default to?**

LAZY.

**10. What does `@Basic` default to?**

EAGER.

**11. Does `@OrderBy` change LAZY to EAGER?**

No. It describes ordering, not fetch strategy.

**12. Why can N+1 still happen with EAGER?**

The provider can use secondary SELECTs for associations needing eager loading, leading to many extra queries when there are multiple root entities.

**13. Why can N+1 still happen with LAZY?**

The application accesses each target collection/entity in a loop, forcing the provider to load each association individually.

**14. How does regular JOIN differ from JOIN FETCH?**

JOIN combines results/conditions; JOIN FETCH requests loading the association.

**15. Why is LEFT JOIN FETCH useful for collections that may be empty?**

It preserves the root entity even when there are no linked elements.

**16. Why should you not fetch two large collections in one query without checking?**

It can produce a row product, increase memory/SQL costs, and hit provider limits.

**17. Should you combine collection fetch joins directly with pagination?**

Be extremely careful because SQL rows multiply by child count, which can lead to in-memory pagination or unexpected results.

**18. How does entity graph `loadgraph` differ from `fetchgraph`?**

`loadgraph` keeps static fetch defaults for attributes not in the graph; `fetchgraph` treats unlisted attributes as LAZY per graph semantics, though providers can fetch extra state.

**19. Can a LAZY association already be loaded when `find` returns?**

Yes. LAZY is a hint, and data can also come from graphs, other queries, caches, or provider mechanisms.

**20. Which JPA API checks whether an attribute is already loaded?**

`PersistenceUnitUtil.isLoaded(entity, "attributeName")`.

**21. Why might an inverse optional `@OneToOne(fetch=LAZY)` mapping still issue SQL early?**

The provider may need to determine whether the entity on the other side exists, depending on proxy/enhancement support.

**22. Does `@Transactional` turn all LAZY associations into EAGER?**

No. It relates to transactions; the fetch plan is still defined separately.

**23. Why is DTO projection suitable for order lists?**

It retrieves the required fields without loading an entity graph just for display.

**24. Can you override the EAGER default of `@ManyToOne` to LAZY yourself?**

Yes, via `fetch = FetchType.LAZY`, noting that LAZY is a hint.

**25. Does the default fetch value change because of `mappedBy` or because the FK sits on the other side?**

No. Defaults depend on the relationship annotation type, not FK placement.

## 44. Comprehensive analysis scenario

Suppose a system has the relationships:

```java
@Entity
class BlogPost {

    @ManyToOne
    private Author author;

    @OneToOne
    private SeoMetadata seo;

    @OneToMany(mappedBy = "post")
    private List<Comment> comments;

    @ManyToMany
    private Set<Tag> tags;

    @ElementCollection
    private List<String> keywords;
}
```

The application has three use cases:

1. **List of 50 posts**: needs only `id`, `title`, `author.displayName`.
2. **Single post detail**: needs post, author, SEO metadata, first 20 comments, and tags.
3. **Analytics**: count comments per post in a month.

### 44.1. Determine default values

| Association | Default |
| --- | --- |
| `author` (`@ManyToOne`) | EAGER |
| `seo` (`@OneToOne`) | EAGER |
| `comments` (`@OneToMany`) | LAZY |
| `tags` (`@ManyToMany`) | LAZY |
| `keywords` (`@ElementCollection`) | LAZY |

### 44.2. Designing the query for the list

Instead of returning managed BlogPosts and serializing the whole graph, use a DTO projection for the fields actually needed. You can explicitly make `author`/`seo` statically LAZY if the provider supports it well and the list screen usually does not need SEO metadata, then use a fetch graph where needed.

### 44.3. Designing the query for details

Since comments need **separate pagination**, do not fetch the entire collection and slice 20 items in Java. Better options:

- Fetch BlogPost together with author/seo via an explicit fetch plan.
- Query 20 Comments by `post.id` with stable sorting.
- Query Tags when the UI needs them, or use a small fetch graph if sizes are reasonable.

### 44.4. Designing the query for analytics

Use `COUNT`, `GROUP BY`, or aggregate SQL on Comment; **do not fetch all comments** and count them in Java.

This problem demonstrates: **Default fetch values are knowledge to remember, while an appropriate fetch plan is a decision that must be made per use case.**

## 45. End-of-lesson takeaways

For the **four relationship mapping types in JPA**, the default rules are:

```text
SINGLE-VALUED ENTITY RELATIONSHIPS
    @ManyToOne  -> EAGER
    @OneToOne   -> EAGER

COLLECTION-VALUED ENTITY RELATIONSHIPS
    @OneToMany  -> LAZY
    @ManyToMany -> LAZY
```

Do not invert the two groups just because your project explicitly configures many single-valued relationships as LAZY. **The specification defaults to EAGER for `@ManyToOne` and `@OneToOne`, and LAZY for `@OneToMany` and `@ManyToMany`.**

Yet memorizing the default table is only the first step. You must understand that:

- **EAGER** is a fetch-plan loading requirement, **not a guarantee of an SQL JOIN**.
- **LAZY** is a hint, **not a guarantee** that data has not been fetched or that no extra SQL will run.
- **Fetch** is independent of cascade, orphanRemoval, optional, mappedBy, and FK ownership.
- **N+1** can occur with both EAGER and LAZY, depending on how the provider executes and how the application accesses data.
- **JOIN FETCH, entity graphs, Criteria fetch, and DTO projections** help specify the data needed per use case, avoiding forcing the entire application to load overly wide graphs.
- **Collection fetch joins** must be weighed carefully when there are multiple collections or pagination.
- **`PersistenceUnitUtil`**, SQL logging, and integration/performance tests on the real provider help determine actual behavior without changing specification defaults.

A good fetch plan does not rely on slogans like "everything LAZY" or "everything EAGER." It starts from the **JPA contract**, continues with the **data each feature actually needs**, and is verified via **observed SQL and performance** in the runtime environment.
