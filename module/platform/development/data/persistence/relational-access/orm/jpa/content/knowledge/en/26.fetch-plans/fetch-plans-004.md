# Impact of Property Access Timing on Data Loading in JPA

## 1. Same entity, yet access timing can decide which SQL runs

In a Java application using **Jakarta Persistence (JPA)**, a query returning an entity does not mean the **entire object graph** related to that entity has been loaded into memory.

Suppose an ordering system has a `PurchaseOrder` entity:

```text
PurchaseOrder
  |
  +-- id
  +-- status
  +-- orderedAt
  +-- customer --------------> Customer
  |
  +-- lines -----------------> List<OrderLine>
                                 |
                                 +-- product --> Product
```

The repository layer fetches a list of orders:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    ORDER BY o.id
    """,
    PurchaseOrder.class
).getResultList();
```

Then one piece of code only prints IDs:

```java
for (PurchaseOrder order : orders) {
    System.out.println(order.getId());
}
```

Another piece of code prints line counts:

```java
for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
```

A third piece of code prints product names:

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(line.getProduct().getName());
    }
}
```

**Three pieces of code receive the exact same list of entities yet can generate vastly different numbers of SQL queries.**

The reason is that the **fetch plan** and **when the application accesses the data** work together to decide when the provider must bring an unloaded association or attribute into memory.

You can visualize this as:

```text
T0: getResultList()
      |
      | SQL loading PurchaseOrders
      v
    PurchaseOrder #101, #102, #103
      |
T1: order.getId()
      |
      | Field already present -> typically no extra SQL needed
      v
    101
      |
T2: order.getLines().size()
      |
      | Uninitialized collection -> may issue SELECT lines
      v
    2
      |
T3: line.getProduct().getName()
      |
      | Product relationship lacks data -> may issue SELECT product
      v
    "Keyboard"
```

This lesson focuses on the core question:

> **At what point is the data of an attribute/relationship requested, and at that point where can the JPA provider obtain the data?**

To answer accurately, we must distinguish **EAGER/LAZY fetch types**, **query fetch plans**, **persistence context state**, **already-loaded/cached data**, and **actual behavior of the property-accessing code**.

---

## 2. Four concepts not to conflate

### 2.1. Entity has been queried

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
```

From this point, `order` is a managed entity if found and still belongs to the open persistence context. However, relationships configured as `LAZY` on `order` may still be unloaded.

### 2.2. Attribute has been loaded

A **loaded** attribute/association means the provider already holds sufficient value to return under its current load state without additional data retrieval for that attribute itself.

Examples:

- `order.id` is usually present once the root entity is retrieved from SQL.
- `order.status` is usually loaded along with basic columns defaulting to EAGER.
- `order.lines` may be uninitialized because it is a LAZY collection.
- `line.product` may currently have only a foreign key or reference; `product.name` has not been fetched yet.

**Loaded** does not mean "every entity reachable from this field is loaded."

### 2.3. Managed vs. detached

**Managed** means the entity belongs to a persistence context. **Detached** means the entity is no longer managed by that context.

A detached entity can still hold some previously loaded data, yet it cannot be expected to load missing data on its own through the closed old context.

### 2.4. EAGER vs. LAZY

- **EAGER** describes a requirement/hint about data that must be retrieved under a fetch strategy; it does not force the provider to use strictly **one SQL JOIN**.
- **LAZY** describes the intent to defer data retrieval until needed; for many mapping types, it is a **hint**, not an absolute promise that the provider will not load early.

An entity may be fetched with a LAZY mapping and still have association data in memory because a query used `JOIN FETCH`, an entity graph requested loading, the association was loaded during an earlier access, or the entity was already in cache.

---

## 3. Fetch plan and access timing are two independent axes

Suppose:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
```

There are two questions:

1. **When retrieving PurchaseOrder, does the fetch plan require loading `lines` immediately?**
2. **After obtaining PurchaseOrder, when does code first need `lines` data?**

If the query does not request fetching `lines` and the provider defers loading the collection:

```text
getResultList()                -> SELECT orders
getStatus()                   -> No SELECT lines needed
getLines()                    -> Returns collection wrapper; may be unloaded
getLines().iterator()         -> Usually needs SELECT lines
getLines().size()             -> May SELECT lines or COUNT depending on provider
getLines().get(0)             -> Usually needs element data
```

If the query has a fetch join:

```sql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

then **`lines`** was requested by the query before returning the root results. Iterating `getLines()` afterward, in the same state without refresh/evict, normally requires no separate collection SELECT.

That is why **the exact same Java code accessing `getLines()`** can emit SQL in one request yet emit no SQL in another.

### 3.1. A reference table

| State before access | Access call | Typical behavior |
|---|---|---|
| Loaded EAGER basic field | `order.getStatus()` | Reads from Java object, no extra SELECT needed. |
| Uninitialized LAZY collection | Iterating `order.getLines()` | May issue SELECT for lines. |
| Fetch-joined LAZY collection | Iterating `order.getLines()` | Reads from loaded collection. |
| LAZY association with entity already managed in context | `getCustomer().getName()` | May need no new SQL thanks to identity map. |
| Unloaded association, closed context | Accessing field requiring load | May fail because no context is available to load. |
| Entity still managed, provider needs no new data | `getId()` or operation with existing state | May need no new SQL. |
| `getReference()` returning uninitialized proxy/reference | Accessing non-ID state | May require SELECT or fail if context unavailable. |

This table describes typical behavior, **not an SQL count guarantee across all providers**. Actual query counts also depend on fetch plans, batching, caching, enhancement, and data.

---

## 4. Fetch defaults of relationship annotations

Merely writing `@ManyToOne` or `@OneToMany` carries default loading implications.

| Mapping | JPA default fetch | Key point to remember |
|---|---|---|
| `@ManyToOne` | **EAGER** | Reading an order can trigger loading customer even if code never calls the getter. |
| `@OneToOne` | **EAGER** | Reading one side can trigger loading the other side. |
| `@OneToMany` | **LAZY** | Collections are usually loaded on demand. |
| `@ManyToMany` | **LAZY** | Collections are usually loaded on demand. |
| `@ElementCollection` | **LAZY** | Collections of basic/embeddable values are usually deferred. |
| `@Basic` | **EAGER** | Ordinary scalar fields are loaded along with the entity. |

Under JPA semantics, **EAGER is a requirement on the provider**, whereas **LAZY is a hint** in applicable cases; the provider may fetch earlier than the developer expects.

### 4.1. Example where default to-one turns a "small query" into a heavy one

```java
@ManyToOne
private Customer customer;
```

If `fetch = FetchType.LAZY` is omitted, the default is **EAGER**.

A query:

```sql
SELECT o FROM PurchaseOrder o
```

can cause the provider to:

- JOIN the Customer table directly into the initial SELECT; **or**
- SELECT orders first, then issue additional SELECTs to satisfy the EAGER association; **or**
- leverage caches or another strategy.

**EAGER does not equate to one SQL JOIN.** A set of entities with an EAGER to-one can still cause N+1 if the provider uses secondary selects.

### 4.2. Explicitly declaring LAZY for to-one when appropriate

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

The goal is to avoid loading Customer just because a list of PurchaseOrders is read when the use case does not yet need customer.

However, **LAZY on to-one may require proxies or bytecode enhancement** and is not a hard promise on SQL timing across all providers/mappings.

### 4.3. Why not set everything to EAGER?

```java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
```

If each order has 100 order lines, fetching 1,000 orders can pull in massive numbers of OrderLines just to display codes/statuses.

Beyond data transfer and memory cost, EAGER can:

- Expand JOIN row counts.
- Create unwanted secondary SELECTs.
- Make per-screen optimization difficult.
- Complicate pagination.
- Cascade loading into other EAGER relationships on children.

EAGER is a choice that needs a **stable business justification**, not a default band-aid for every lazy-loading error.

---

## 5. Running entity example throughout the lesson

We use four entities: `Customer`, `PurchaseOrder`, `OrderLine`, `Product`.

### 5.1. `Customer` entity

```java
package com.example.fetch;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    protected Customer() {}

    public Customer(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Empty name");
        }
        this.fullName = fullName;
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
}
```

### 5.2. `Product` entity

```java
package com.example.fetch;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160)
    private String name;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal price;

    protected Product() {}

    public Product(String name, BigDecimal price) {
        if (name == null || name.isBlank() ||
                price == null || price.signum() < 0) {
            throw new IllegalArgumentException("Invalid product");
        }
        this.name = name;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
}
```

### 5.3. `PurchaseOrder` entity

```java
package com.example.fetch;

import jakarta.persistence.*;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 30)
    private String status;

    @Column(name = "ordered_at", nullable = false)
    private LocalDateTime orderedAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY,
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(
            Customer customer,
            String status,
            LocalDateTime orderedAt
    ) {
        this.customer = Objects.requireNonNull(customer);
        this.status = Objects.requireNonNull(status);
        this.orderedAt = Objects.requireNonNull(orderedAt);
    }

    public void addLine(Product product, int quantity) {
        lines.add(new OrderLine(this, product, quantity));
    }

    public Long getId() { return id; }
    public String getStatus() { return status; }
    public LocalDateTime getOrderedAt() { return orderedAt; }
    public Customer getCustomer() { return customer; }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

**Note on collection wrappers:** for instance, `getLines()` returns an unmodifiable view of the persistent collection. `Collections.unmodifiableList` does not force initializing the entire collection merely by wrapping it under the Java contract, yet certain operations on the view are forwarded to the underlying persistent collection and can trigger loading. To inspect loaded state, do not guess SQL via getters/views; use the tool shown later.

### 5.4. `OrderLine` entity

```java
package com.example.fetch;

import jakarta.persistence.*;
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

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    OrderLine(PurchaseOrder order, Product product, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be > 0"
            );
        }
        this.order = Objects.requireNonNull(order);
        this.product = Objects.requireNonNull(product);
        this.quantity = quantity;
    }

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}
```

To-one associations are explicitly marked `LAZY`. If `fetch` were omitted on `@ManyToOne`, the JPA default would be EAGER and the initial SQL trace could look quite different.

### 5.5. Reference DDL

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    price DECIMAL(15, 2) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id),
    CONSTRAINT fk_line_product
        FOREIGN KEY (product_id)
        REFERENCES products(id)
);

CREATE INDEX ix_lines_order ON order_lines(order_id);
CREATE INDEX ix_lines_product ON order_lines(product_id);
CREATE INDEX ix_orders_customer ON purchase_orders(customer_id);
```

The DDL is illustrative; IDENTITY syntax and column types vary by database.

---

## 6. Sample data and three observation points

Suppose the database contains:

| Order | Customer | Status | Lines |
|---|---|---|---|
| Order#101 | An | NEW | Keyboard × 1; Mouse × 2 |
| Order#102 | An | PAID | No lines |
| Order#103 | Bình | NEW | Monitor × 1 |

And three products:

```text
Product#1: Keyboard
Product#2: Mouse
Product#3: Monitor
```

**T0 — Querying root entities**

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o FROM PurchaseOrder o
    ORDER BY o.id
    """,
    PurchaseOrder.class
).getResultList();
```

In a provider choosing true LAZY behavior for `lines` and `customer`, conceptual SQL:

```sql
SELECT
    o.id,
    o.status,
    o.ordered_at,
    o.customer_id
FROM purchase_orders o
ORDER BY o.id;
```

**T1 — Reading only basic fields**

```java
for (PurchaseOrder order : orders) {
    System.out.println(order.getId() + " " + order.getStatus());
}
```

Because `id` and `status` were loaded in the root query, normally no extra SQL is issued.

**T2 — Reading lines**

```java
for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
```

If the collections are uninitialized, the provider may issue:

```sql
SELECT * FROM order_lines WHERE order_id = 101;
SELECT * FROM order_lines WHERE order_id = 102;
SELECT * FROM order_lines WHERE order_id = 103;
```

With a provider having "extra-lazy"/collection-size optimization, it might issue `SELECT COUNT(*)` instead of loading all lines for `size()`. **JPA does not mandate an exact SQL strategy for `size()` across all providers.**

**T3 — Reading product names**

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(line.getProduct().getName());
    }
}
```

The provider may continue fetching Products if they are not yet in the persistence context or cache.

### 6.1. Takeaway from the example

It is not only `getResultList()` that generates SQL. **The point in the call stack where an unloaded attribute is first needed** can be where the provider issues a query.

This affects:

- Number of DB round-trips.
- API latency.
- Duration the persistence context/connection is held.
- Likelihood of errors when entities become detached.
- Data visibility if queries occur at different times.
- Performance predictability when refactoring code.

---

## 7. What operations count as "accessing an attribute"?

Calling a direct getter is not the only thing that reads data. Many indirect operations can also cause an association to be used.

| Operation | Might require loading missing data? | Why |
|---|---|---|
| `order.getId()` | Usually no | ID is typically already known, even on some proxies. |
| `order.getStatus()` | Usually no if basics loaded | Basic fields default to EAGER. |
| `order.getCustomer()` | Depends on provider/mapping | May return a proxy/reference or initialize the association. |
| `order.getCustomer().getFullName()` | Yes | Needs a non-ID field of Customer. |
| `order.getLines()` | Depends on getter implementation | May return an uninitialized wrapper. |
| `order.getLines().size()` | Yes | Needs size; may load collection or query COUNT. |
| `order.getLines().iterator()` | Yes | Needs elements to iterate. |
| `order.getLines().stream().map(...)` | Yes | Terminal operations usually iterate elements. |
| `order.toString()` | Yes if method reads relations | Logging/debugging accidentally invokes getters. |
| `Objects.equals(order.getLines(), ...)` | Possibly | Comparing collections may require elements. |
| Entity `hashCode()/equals()` | Possibly if code reads relations | Equality implementation may trigger loading. |
| JSON/XML serialization | Yes | Serializer may recursively call getters. |
| Mapping entity to DTO | Yes | Mapper reads each configured field. |
| Template engine / UI view | Yes | Accesses nested properties during rendering. |
| IDE debugger object inspection | Possibly | Evaluating getters/`toString` can issue SQL. |
| `PersistenceUnitUtil.isLoaded(...)` | Used to observe loaded state | Must not be treated as a data-fetching action. |

A practical rule:

> **Reaching the point where the actual value of an association is needed is the boundary that can trigger SQL—not necessarily the place where the entity was originally fetched.**

### 7.1. Do not rely on "the first getter runs no query"

A provider may:

- Use proxies.
- Use bytecode enhancement.
- Use persistent collection wrappers.
- Have already fetched the association from the query.
- Have an entry in the first-level/second-level cache.
- Fetch early even though the mapping is marked LAZY.

Therefore, do not write business logic depending on the assumption that **"calling `getCustomer()` is always free while `getCustomer().getName()` always issues a SELECT."** That is only an illustrative mental model commonly seen with proxies.

### 7.2. A small logging change can alter performance

Example:

```java
log.debug("Processing order {}", order);
```

If `PurchaseOrder.toString()` contains:

```java
@Override
public String toString() {
    return "PurchaseOrder{id=" + id
        + ", lines=" + lines
        + ", customer=" + customer
        + "}";
}
```

then formatting the object can force the provider to read associations.

As a result, merely turning on debug logging can increase SQL counts. A safer approach:

```java
log.debug(
    "Processing order id={}, status={}",
    order.getId(),
    order.getStatus()
);
```

Do not include collections or nested entities in an entity's default `toString`.

---

## 8. `@PostLoad` and entity listeners do not guarantee all associations are loaded

A lifecycle callback:

```java
@PostLoad
private void afterLoad() {
    // Called when JPA loads/refreshes the entity per lifecycle.
}
```

can create a misconception:

> "If `@PostLoad` has run, then all entity attributes and relationships have finished loading."

**False.** `@PostLoad` on the root entity does not mean all LAZY associations in the graph have been initialized.

### 8.1. Callbacks can accidentally trigger extra loading

Example to avoid abusing:

```java
@PostLoad
private void afterLoad() {
    int count = lines.size(); // May force loading the collection.
    // ...
}
```

If the callback on every PurchaseOrder touches `lines`, a query loading 100 orders can trigger many SELECTs to read lines.

Beyond performance, callbacks interacting with relationship graphs have limitations regarding lifecycle, queryability, portability, and side effects. In clean applications, keep callbacks lightweight on local entity state, leaving fetch selection to the repository/use case.

### 8.2. When does @PostLoad occur?

It is tied to loading/refreshing a managed entity in the JPA lifecycle. It is **not a "whenever a getter is called" callback** and does not re-run just because a LAZY collection is accessed.

### 8.3. Do not design events around "an association was just lazy-loaded"

Standard JPA callbacks do not provide a universal event like `@PostLazyCollectionInitialize` for every association. Fine-grained collection-initialization hooks are provider extensions, if available at all, rather than portable JPA APIs.

If a use case needs to measure lazy loads, use SQL logging/metrics or provider instrumentation instead of attaching domain events to getters.

---

## 9. Persistence context: where lazy loading happens

A persistence context manages entity identity, state, and lifecycle. Normally it is tied to an `EntityManager`.

### 9.1. Inside an open context

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

    // If lines is LAZY and unloaded, it may load here.
    int lineCount = order.getLines().size();

    tx.commit();
} finally {
    if (tx.isActive()) tx.rollback();
    em.close();
}
```

At the time of `getLines().size()`, the entity is managed and the context has the means to execute an additional SQL query.

### 9.2. After the context closes

```java
PurchaseOrder order;

EntityManager em = emf.createEntityManager();

try {
    order = em.find(PurchaseOrder.class, orderId);
} finally {
    em.close();
}

// Entity is now detached; lines may remain unloaded.
System.out.println(order.getLines().size());
```

If `lines` was not initialized before closing, the provider no longer has an open persistence context to load data. With Hibernate, a common error is:

```text
org.hibernate.LazyInitializationException:
failed to lazily initialize a collection ... no Session
```

`LazyInitializationException` is a **Hibernate** exception, not a standard exception name required by JPA across all providers.

### 9.3. Transaction and persistence context are not identical

A transaction is an atomicity/commit/rollback boundary; a persistence context is where entities are managed.

In some environments, a persistence context can remain open after the transaction ends, or be an extended persistence context. Whether lazy loading works outside a transaction depends on the provider, EntityManager type, connection/transaction policy, and configuration.

Therefore:

- **Do not claim** "committing always detaches entities immediately."
- **Do not claim** "as long as a Java EntityManager reference exists, lazy loading always works."
- **Do not recommend** intentionally relying on lazy loading issuing SQL outside a transaction.

The safe strategy is to **load the data needed by the use case within a controlled boundary**, then return DTOs to outer layers when appropriate.

### 9.4. `em.clear()` detaches entities

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.clear();

order.getLines().size(); // May fail if lines were not loaded.
```

`clear` does not delete Java objects. It detaches managed entities and unflushed pending changes can be lost, so do not use `clear` casually "for speed." The lesson here is that **still having an object reference does not mean a path to load associations still exists**.

### 9.5. `em.detach(order)`

```java
em.detach(order);
```

detaches only that specific entity, subject to any `DETACH` cascade rules in the mapping. An unloaded LAZY association on a detached entity should not be expected to fetch further through the old context.

---

## 10. What happens when an association is loaded before detaching?

Example:

```java
PurchaseOrder order;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    order = em.find(PurchaseOrder.class, orderId);

    // Intentionally initialize lines inside the persistence context.
    order.getLines().size();

    tx.commit();
} finally {
    if (tx.isActive()) tx.rollback();
    em.close();
}

// Lines elements were retrieved before detaching.
for (OrderLine line : order.getLines()) {
    System.out.println(line.getQuantity());
}
```

Where the provider actually initialized the collection, iterating the loaded list after detaching can work because the data sits in Java memory.

However:

```java
line.getProduct().getName()
```

can still fail if each line's `product` association was not loaded.

### 10.1. "Collection loaded" does not mean "whole graph loaded"

```text
PurchaseOrder                 loaded
  |
  +-- lines                   loaded
        |
        +-- Line#1            loaded
        |     |
        |     +-- product     may be unloaded
        |
        +-- Line#2            loaded
              |
              +-- product     may be unloaded
```

If the API needs to display product names, specify the **attribute path**:

```text
PurchaseOrder.lines[*].product.name
```

and provide the corresponding fetch plan instead of merely initializing `PurchaseOrder.lines`.

### 10.2. Merge is not a "load all missing data" mechanism

```java
PurchaseOrder managedCopy = em.merge(detachedOrder);
```

`merge` copies a detached entity's state per JPA semantics into a managed entity; it is **not a promise** that all LAZY associations in the graph are initialized.

If you need to load data for reading, query/fetch per use case instead of using `merge` as a trick to restore lazy loading.

---

## 11. `getReference()` and query timing

JPA allows obtaining a reference:

```java
PurchaseOrder reference =
    em.getReference(PurchaseOrder.class, orderId);
```

The API's goal is to obtain a reference to an identity without immediately loading all state.

In some providers:

```java
Long id = reference.getId();
```

may need no SELECT, since the ID is already known.

Yet when calling:

```java
String status = reference.getStatus();
```

the provider may have to query the entity. If the ID does not exist, an `EntityNotFoundException` may be reported when state is accessed, or the provider may check earlier.

### 11.1. Do not use `getReference` to guarantee "zero DB hits"

`getReference` may return a proxy/reference; how far querying is deferred, which methods trigger initialization, and when a missing identity is detected depend on the provider.

When you only want to assign an FK to an entity with a known ID:

```java
Customer customerRef =
    em.getReference(Customer.class, customerId);
```

this can help assign an association without loading the full Customer if the relationship and transaction are valid. However, when you need to validate that the customer exists or check business rules on Customer, perform proper validation; a reference does not replace business verification.

---

## 12. `@Basic(fetch = LAZY)` and non-association attributes

Not only relationships have fetch strategies. Basic fields also have `@Basic(fetch=...)`.

Example of large document content:

```java
@Entity
@Table(name = "documents")
public class Document {

    @Id
    private Long id;

    @Column(name = "title", nullable = false)
    private String title;

    @Lob
    @Basic(fetch = FetchType.LAZY)
    @Column(name = "body_text")
    private String bodyText;

    protected Document() {}

    public String getTitle() { return title; }
    public String getBodyText() { return bodyText; }
}
```

Intent:

- Document list queries display only `title`.
- Large `bodyText` is loaded only when the user opens details.

**However:** `@Basic(fetch = FetchType.LAZY)` is a hint. A provider may require bytecode enhancement/instrumentation to lazy-load basic fields. If not configured properly, the initial SQL can still SELECT `body_text`.

### 12.1. More reliable approach when fields are very large

Split the data into a secondary entity:

```text
Document
  id
  title

DocumentBody
  id / document_id
  body_text
```

Then document list queries exclude the body column by schema design, or use a projection selecting only id/title.

### 12.2. Projection is an explicit way to control SELECT columns

```java
List<DocumentListRow> rows = em.createQuery(
    """
    SELECT NEW com.example.fetch.DocumentListRow(
        d.id,
        d.title
    )
    FROM Document d
    ORDER BY d.id
    """,
    DocumentListRow.class
).getResultList();
```

DTO:

```java
package com.example.fetch;

public record DocumentListRow(Long id, String title) {}
```

This avoids constructing full `Document` entities and hoping the provider skips `bodyText`. The query selects only the scalar expressions used for the DTO.

### 12.3. Embedded values

An `@Embedded` is usually a group of fields inside entity state. Do not infer that just because Java has an `Address address` object, it is fetched like a to-one entity association. Basic/embeddable loading rules depend on mapping and provider enhancement, not the LAZY default of collection relationships.

---

## 13. `@OneToOne` and LAZY cases harder than expected

Example:

```java
@Entity
public class Account {

    @Id
    private Long id;

    @OneToOne(
        mappedBy = "account",
        fetch = FetchType.LAZY
    )
    private AccountProfile profile;
}
```

And the FK-owning side:

```java
@Entity
public class AccountProfile {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", unique = true)
    private Account account;
}
```

On the `AccountProfile.account` side, the foreign key lets the provider create a reference to Account.

On the `Account.profile` side with `mappedBy`, the Account table has no FK to profile. The provider may need to check **whether a profile exists** to know whether the property is null or can be proxied. Depending on the provider, optionality, ID strategy, and bytecode enhancement, it can issue SQL early despite `fetch = LAZY`.

### 13.1. Lesson on access timing

`@OneToOne(fetch = LAZY)` does not prove that:

```java
Account account = em.find(Account.class, id);
```

runs strictly **one SQL** and never touches the profile table. Measure the actual SQL.

### 13.2. Options when stricter deferral is needed

- Review FK placement and ownership.
- Consider shared primary key mapping with `@MapsId` when it fits the domain.
- Use bytecode enhancement/provider features if supported.
- Separate account list queries from profile queries.
- Use DTOs for screens that do not need profile.
- Write integration tests against the target provider/dialect.

Do not distort relationship design and corrupt the data model just to save one SQL query.

---

## 14. LAZY relationships already present in the identity map or cache

Suppose:

```java
Customer customer = em.find(Customer.class, customerId);

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

String name = order.getCustomer().getFullName();
```

If `order.customer` points to the exact already-managed Customer, the provider can reuse the entity with that identity in the persistence context. Accessing `getFullName()` may then need no extra SELECT.

Calling the same code in a fresh context without Customer may cause the provider to issue a SELECT.

### 14.1. First-level cache

The persistence context holds one managed instance per entity identity. It can make SQL disappear when testing "a second time," yet that does not mean the query/fetch plan itself changed.

### 14.2. Second-level cache

If the provider enables a shared cache, data can be served from cache without a DB round-trip, even when the association needs to be initialized at access time.

Notes:

- "No SQL" does not mean "no loading/initialization work."
- Cache hit rates depend on data, policies, and invalidation.
- An entity may come from the second-level cache while a collection lacks a cache entry.
- Query cache differs from entity/collection cache.

### 14.3. How to test properly

To observe SQL fetch timing:

1. Build a deterministic fixture.
2. Use a **fresh** persistence context.
3. Establish the cache policy/test setup.
4. Execute the query and mark timestamps.
5. Observe SQL before/after accessing fields.
6. Repeat across the use case, not just on a single entity previously loaded in the same context.

Do not let test case A warm the cache and conclude test case B "has no N+1."

---

## 15. N+1: access timing inside a loop turns 1 query into many queries

One of the most severe impacts of LAZY loading appears when code iterates over many root entities.

### 15.1. Example initial query

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o FROM PurchaseOrder o
    ORDER BY o.id
    """,
    PurchaseOrder.class
).getResultList();
```

The provider may run one root SELECT.

### 15.2. A loop accessing the association

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        // process line
    }
}
```

If each `order.lines` is initially unloaded, the provider may execute:

```sql
SELECT ... FROM purchase_orders ORDER BY id;  -- 1 query

SELECT ... FROM order_lines WHERE order_id = 101;
SELECT ... FROM order_lines WHERE order_id = 102;
SELECT ... FROM order_lines WHERE order_id = 103;
-- additional query per order requiring lazy loading
```

This is the **N+1** pattern: one query retrieves N root entities, followed by roughly N queries to load each collection.

### 15.3. N+1 on nested associations

Once lines are loaded:

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(line.getProduct().getName());
    }
}
```

Many more queries for unloaded `Product`s can appear.

When products are shared across multiple lines, first-level/second-level caches can help avoid repeating SELECTs for the same product identity; however, if each line has a different product, the risk of many queries remains.

### 15.4. Why does the issue appear in the service/serializer rather than the repository?

The repository runs the root query at T0. The extra SQL fires at T1 when code calls the getter:

```text
OrderRepository.findRecentOrders()
   |
   +-- SELECT orders (1 query)
   |
   v
OrderService.buildResponse()
   |
   +-- for each order -> getLines()
                          |
                          +-- SELECT lines per order
```

If you profile SQL only inside the repository method and conclude "the query is very fast," you miss the entire cost incurred in the layer consuming the result.

**Measure across the whole use case/request**, not just a list-fetching method.

---

## 16. Solution 1: `JOIN FETCH` when the association is known to be needed

When a screen needs Order along with its list of lines:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.id
    """,
    PurchaseOrder.class
).getResultList();
```

`LEFT JOIN FETCH` instructs the provider to load `lines` together with the Order results. LEFT is used instead of INNER to keep orders that have no lines.

### 16.1. `JOIN` vs. `JOIN FETCH`

```sql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
```

Regular JOIN serves **filtering/combining data** and does not guarantee `o.lines` is initialized.

```sql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.lines
```

`JOIN FETCH` requests **loading the association**. Because it is an INNER JOIN, PurchaseOrders without lines can be excluded.

```sql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

`LEFT JOIN FETCH` retains orders without lines as well.

### 16.2. Do not use INNER FETCH JOIN if empty parents must be kept

With sample data:

```text
Order#101 has 2 lines
Order#102 has 0 lines
Order#103 has 1 line
```

`JOIN FETCH o.lines` (inner) excludes Order#102 from the join result.

`LEFT JOIN FETCH o.lines` keeps Order#102 with an empty collection.

### 16.3. Why pay attention to DISTINCT?

When joining a collection, an Order with multiple lines produces multiple **combined SQL rows**:

```text
Order#101 + Line#1
Order#101 + Line#2
Order#102 + NULL
Order#103 + Line#3
```

`SELECT DISTINCT o` expresses the desire for a deduplicated root entity list in JPQL. However, how providers deduplicate entities and how SQL DISTINCT interacts with child columns can vary; SQL may still return multiple rows for the same Order to populate the collection.

Do not assume `DISTINCT` always reduces the total data transferred from the DB.

### 16.4. Fetch join is not "the more the better"

```sql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines l
LEFT JOIN FETCH l.product
```

The snippet above only illustrates the idea of fetching nested associations; in **portable JPQL**, fetch joins have restrictions on aliasing the fetched object, so using alias `l` on a fetch join and navigating further is not guaranteed syntax across all providers.

In practice, you can:

- Query the root with `LEFT JOIN FETCH o.lines`.
- Use an entity graph subgraph to request loading `lines.product`.
- Query projections for the data actually needed.
- Use verified provider-specific HQL extensions if choosing to depend on Hibernate.

### 16.5. Fetch join and collection filtering

A query trying to fetch only lines with high quantities:

```sql
-- Do not treat this as a portable JPQL pattern for loading full collections:
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines l
WHERE l.quantity > 5
```

Beyond standard fetch-join alias/predicate restrictions, filtering children directly on a fetch join can cause the loaded collection to be **incomplete**, creating confusion between "all lines" and "matching lines."

If filtered data is needed in an API, a DTO projection may be more appropriate:

```sql
SELECT NEW com.example.fetch.OrderLineRow(
    o.id,
    l.id,
    l.quantity
)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity > :minimum
```

`OrderLineRow` is a DTO designed for this projection; the constructor must match types/arguments.

---

## 17. Solution 2: Entity graph selects needed data per use case

Sometimes the same entity is needed, yet each screen has different needs.

- Order list: only status, date, customer name.
- Order details: customer, lines, product.
- Financial report: order ID + aggregate totals.

Instead of making all relationships EAGER, use an **entity graph** per use case.

### 17.1. Declaring a graph

```java
@Entity
@NamedEntityGraph(
    name = "PurchaseOrder.withCustomerAndLines",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode("lines")
    }
)
public class PurchaseOrder {
    // Fields as in the previous example.
}
```

If the entity already has `@Entity` and mappings, simply add `@NamedEntityGraph` on the same class; the snippet shows placement, not declaring a second `PurchaseOrder` class.

### 17.2. Applying `fetchgraph` to `find`

```java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.withCustomerAndLines");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

Intent: when fetching the root, fetch the attributes declared in the graph; unspecified attributes are handled per fetch-graph semantics.

### 17.3. `fetchgraph` and `loadgraph`

Two standard hints:

- `jakarta.persistence.fetchgraph`: attributes in the graph are requested **EAGER**; attributes not in the graph are treated as **LAZY** per graph semantics (providers may still fetch more, and implementation differences exist for static EAGER mappings).
- `jakarta.persistence.loadgraph`: attributes in the graph are requested **EAGER**; attributes not in the graph retain the mapping's **static/default fetch strategy**.

Example:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.loadgraph",
    graph
);

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId, hints);
```

Older JPA 2.x codebases use the `javax.persistence.fetchgraph`/`javax.persistence.loadgraph` namespace; pick the hint name matching your actual platform and version.

### 17.4. Dynamic entity graph

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer", "lines");
```

You can combine subgraphs for nested relationships:

```java
Subgraph<OrderLine> linesGraph =
    graph.addSubgraph("lines", OrderLine.class);

linesGraph.addAttributeNodes("product");
```

With a compliant provider, the graph describes:

```text
PurchaseOrder
  +-- customer
  +-- lines
        +-- product
```

**The graph's goal is to specify which attributes must be loaded**, not to guarantee the provider uses a single SQL JOIN. The provider may load via JOINs, secondary selects, or multiple steps to satisfy fetch semantics.

### 17.5. Applying a graph to a query

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.status = :status
    """,
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

After the query, paths in the graph are expected to be loaded per graph semantics, regardless of the provider's SQL shape.

### 17.6. Entity graphs do not automatically solve every problem

If a graph contains large collections:

- It can still generate many SQL rows.
- It can be impacted by pagination.
- It can overload memory.
- It can fetch more than actually needed.
- If the root entity was already managed beforehand, identity-map state and fetch behavior must be tested.

Do not create one "whole-domain graph" and use it for every request.

---

## 18. Solution 3: Projection/DTO for use cases needing only a few fields

If a list screen needs only:

```text
orderId
status
customerName
```

there is no need to return `PurchaseOrder` entities and call `order.getCustomer().getFullName()` in a loop.

DTO:

```java
package com.example.fetch;

public record OrderSummary(
    Long orderId,
    String status,
    String customerName
) {}
```

JPQL:

```java
List<OrderSummary> summaries = em.createQuery(
    """
    SELECT NEW com.example.fetch.OrderSummary(
        o.id,
        o.status,
        c.fullName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    ORDER BY o.id
    """,
    OrderSummary.class
).getResultList();
```

Since `PurchaseOrder.customer` is mandatory (`optional=false`, FK NOT NULL), INNER JOIN can be appropriate. If the relationship is optional and orders without customers must be kept, use LEFT JOIN and corresponding nullable DTO fields.

### 18.1. Why does a DTO partially solve the fetch-timing question?

The result returns the selected scalar values. Post-query code reads `summary.customerName()` directly; it never needs to defer loading a Customer entity.

Benefits:

- SQL projection closely matches screen requirements.
- Does not return managed entity graphs to the API.
- Avoids lazy loading outside transactions by serializers.
- Easy to paginate parent rows when projecting at the right grain.
- Reduces the risk of accidentally accessing unneeded associations.

### 18.2. DTOs do not avoid heavy SQL if the query still joins unboundedly

If a projection joins multiple collections, row counts can still multiply. DTOs control **only the selected data**; they do not automatically guarantee proper aggregation or pagination.

### 18.3. When only line count is needed, use aggregates instead of initializing collections

```java
public record OrderLineCount(Long orderId, Long lineCount) {}
```

```java
List<OrderLineCount> counts = em.createQuery(
    """
    SELECT NEW com.example.fetch.OrderLineCount(
        o.id,
        COUNT(l)
    )
    FROM PurchaseOrder o
    LEFT JOIN o.lines l
    GROUP BY o.id
    ORDER BY o.id
    """,
    OrderLineCount.class
).getResultList();
```

For an order with no lines, `COUNT(l)` is 0.

This avoids loading all `OrderLine` entities just to call `order.getLines().size()`. If multiple associations are joined simultaneously, watch for row multiplication and choose the right counting expression.

---

## 19. Solution 4: batch fetching and subselect fetching

When it is not feasible to JOIN FETCH all collections, secondary query counts can be optimized with **batch fetching**.

### 19.1. The idea

Instead of:

```sql
SELECT ... FROM order_lines WHERE order_id = 101;
SELECT ... FROM order_lines WHERE order_id = 102;
SELECT ... FROM order_lines WHERE order_id = 103;
```

the provider can group them:

```sql
SELECT ...
FROM order_lines
WHERE order_id IN (101, 102, 103);
```

Goal: still defer the collection until needed, yet load multiple collections per batch to reduce round-trips.

### 19.2. Is that a standard JPA API?

**Detailed batch-fetch and subselect-fetch strategies are usually provider extensions**, not a `@BatchSize` annotation standardized by Jakarta Persistence.

Hibernate example:

```java
// Hibernate-specific:
@org.hibernate.annotations.BatchSize(size = 32)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

Or Hibernate's default batch size configuration depending on version.

Do not assume the code above works on EclipseLink or every JPA provider.

### 19.3. Subselect fetching

Some providers can load collections for multiple parents via a secondary query based on the previously fetched parent set. Exact SQL, trigger timing, and memory footprint vary by provider.

In Hibernate, `@Fetch(FetchMode.SUBSELECT)` is an extension relevant to this case.

### 19.4. Choosing between JOIN FETCH and batching

| Strategy | Suitable when | Risks |
|---|---|---|
| `JOIN FETCH` | Association needed immediately, moderate child count. | SQL row multiplication, hard pagination. |
| Entity graph | Want declarative fetch per use case. | No direct control over SQL shape, may over-fetch. |
| Batch fetching | Many roots, LAZY associations accessed later. | Provider-specific; still issues batched queries. |
| Subselect fetching | Collections of a related set of roots. | SQL/memory provider-dependent, may over-load. |
| DTO projection | Only a few fields/aggregates needed. | No managed entity graph for domain mutations. |

**Do not optimize for a single query count:** one JOIN query returning a million rows can be worse than three small SELECTs returning just the required data.

---

## 20. Pagination and collection fetch timing

Suppose an API needs **a page of 20 orders**, each with its lines.

One idea:

```java
List<PurchaseOrder> page = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

Problem: one order can produce many SQL rows. Limiting SQL rows and limiting root entities are not equivalent. Some providers may warn, paginate in memory, or use another mechanism.

### 20.1. Two steps to paginate roots before fetching collections

**Step 1 — fetch IDs for the page:**

```java
List<Long> ids = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    ORDER BY o.id
    """,
    Long.class
)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
```

**Step 2 — fetch data for those IDs:**

```java
List<PurchaseOrder> orders;

if (ids.isEmpty()) {
    orders = List.of();
} else {
    orders = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        LEFT JOIN FETCH o.lines
        WHERE o.id IN :ids
        """,
        PurchaseOrder.class
    ).setParameter("ids", ids)
     .getResultList();
}
```

Points to consider:

- `IN :ids` **does not guarantee preserving the page ID order**. Re-sort by the ID list or add an appropriate ORDER BY.
- With large pages, DBs have parameter/IN-list limits requiring batching.
- Two queries may observe different data if another transaction commits updates in between; isolation must meet business requirements.
- If `lines.product` is also needed, configure an additional fetch plan; fetching lines alone does not ensure products are loaded.
- The collection fetch query can still return many SQL rows, though it **no longer applies row limits directly before distinguishing root IDs**.

### 20.2. Do not use LAZY as an excuse to paginate carelessly

If you only want to show a list page, a DTO query for 20 orders can be cheaper than loading all lines. When the user opens details, run a dedicated query for that order.

This designs **fetch timing around user interaction** rather than just an annotation.

---

## 21. Impact of access timing on data consistency

LAZY loading can issue SQL **after** the root query—sometimes across a different transaction boundary or snapshot if the application is structured carelessly.

Example:

```text
T1: SELECT PurchaseOrder#101, status=NEW
T2: Another transaction INSERTs another OrderLine for #101, COMMIT
T3: Application iterates order.getLines()
    -> SELECT lines for #101
```

If transaction isolation permits seeing new changes between SELECTs, accessing `lines` at T3 may see data from a different snapshot than the root at T1.

This is not a Hibernate-specific bug; it stems from **multiple queries occurring at different times and transaction isolation**.

### 21.1. Transaction snapshots vary by isolation level

Under `READ COMMITTED` in many RDBMSs, each SQL statement can observe data committed as of that statement; exact behavior depends on the database.

Under other isolation/snapshot levels, repeatable reads can be more consistent within a transaction.

Do not conclude from `fetch = LAZY` that the whole graph's data is snapshotted at the same moment as the root query.

### 21.2. Does JOIN FETCH solve all consistency issues?

Not entirely.

- JOIN FETCH can load the root and association in one SQL statement, letting data be observed within the same statement on databases with corresponding snapshot semantics.
- However, other unfetched associations can still be loaded later.
- Business workflows may need locks/version checks across multiple rows.
- One SQL statement does not solve all concurrent updates or aggregate complexity.

For strong invariants, coordinate fetch plans with **transaction isolation, locking, and domain modeling**.

### 21.3. Avoid mixing request rendering with uncontrolled DB loading

If an HTML template or JSON serializer silently triggers queries after service business logic finishes, the code cannot clearly control when the data snapshot is taken.

Prefer building DTOs inside the transaction/service boundary with exactly the required data and returning immutable results to the presentation layer.

---

## 22. Accessing after a transaction in Spring: understanding `@Transactional`

A service:

```java
@Service
public class OrderService {

    private final EntityManager em;

    public OrderService(EntityManager em) {
        this.em = em;
    }

    @Transactional(readOnly = true)
    public OrderSummaryDto getSummary(Long id) {
        PurchaseOrder order =
            em.find(PurchaseOrder.class, id);

        return new OrderSummaryDto(
            order.getId(),
            order.getStatus(),
            order.getCustomer().getFullName()
        );
    }
}
```

Here the DTO is built **inside the transaction**. The `customer` relationship can lazy-load when `getFullName()` is called, before the method returns.

If the service returns the entity:

```java
@Transactional(readOnly = true)
public PurchaseOrder getOrder(Long id) {
    return em.find(PurchaseOrder.class, id);
}
```

and the controller/serializer later iterates `order.getLines()`, behavior depends on whether the persistence context is still open. Lazy initialization failures or SQL running outside the expected service transaction can occur.

### 22.1. `readOnly = true` does not mean every attribute auto-loads

`@Transactional(readOnly = true)` is metadata/framework behavior regarding transaction optimization/intent. It **does not turn LAZY associations into EAGER**, does not alter the fetch plan, and does not determine SQL counts.

### 22.2. Open Session In View (OSIV)

Some Spring/Hibernate applications use **Open Session/EntityManager In View**, keeping the persistence context open until response rendering.

Benefit: serializers/templates can lazy-load even after the service method finishes.

Trade-offs:

- SQL can fire unexpectedly in the web layer.
- Easy to mask N+1.
- Transaction/connection behavior becomes harder to predict.
- Response latency depends on how many nested associations are touched.
- Presentation layer depends on persistence behavior.

OSIV does not fix the root issue of an **unclear fetch plan**. Large APIs usually benefit when queries/DTOs supply exact data before rendering.

### 22.3. Self-invocation does not start a new transaction

In Spring's proxy-based transaction management, calling `this.someTransactionalMethod()` from the same object may bypass proxy advice. If you think LAZY access is inside a transaction because an internal method has an annotation, yet transaction advice was never triggered, behavior can differ from expectations.

Design transaction boundaries on services invoked properly through the framework and write integration tests following real call paths.

---

## 23. JSON serialization is a dangerous "attribute accessor"

Suppose a REST controller returns an entity:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder getOrder(@PathVariable Long id) {
    return orderService.findById(id);
}
```

The JSON serializer may invoke:

```text
getId()
getStatus()
getCustomer()
getLines()
  -> for each line:
       getProduct()
       getOrder()
       ...
```

If the graph is bidirectional:

```text
PurchaseOrder.lines -> OrderLine.order -> PurchaseOrder.lines ...
```

you can encounter:

- N+1 and many lazy SELECTs.
- Lazy initialization exceptions if detached.
- Serialization cycles.
- Oversized responses.
- Unintended exposure of internal data.
- Timeouts on multi-level graphs.

### 23.1. JSON ignore annotations do not equal fetch tuning

A serializer library annotation like `@JsonIgnore` can stop the serializer from entering a specific field, yet it does not change JPA semantics or optimize query fetch plans across use cases.

Similarly, having a serializer module for Hibernate proxies may change error/N+1 behavior, but does not remove the need to design response contracts.

### 23.2. Create DTOs explicitly showing the data used

```java
public record OrderDetailsDto(
    Long id,
    String status,
    String customerName,
    List<LineDto> lines
) {}

public record LineDto(
    Long productId,
    String productName,
    int quantity
) {}
```

In the service, state explicitly that you need:

```text
PurchaseOrder.id
PurchaseOrder.status
PurchaseOrder.customer.fullName
PurchaseOrder.lines[*].product.id
PurchaseOrder.lines[*].product.name
PurchaseOrder.lines[*].quantity
```

Then run an appropriate query/graph and convert entity → DTO **before the persistence context closes**, or use a dedicated DTO projection.

This moves attribute access timing from a hidden location (the serializer) to an explicit location (the service/query).

---

## 24. Using `PersistenceUnitUtil.isLoaded` to observe state

JPA provides a portable API to check loaded state.

```java
import jakarta.persistence.PersistenceUnitUtil;

PersistenceUnitUtil util =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil();
```

Check an entity:

```java
boolean loadedEntity = util.isLoaded(order);
```

Check an attribute:

```java
boolean linesLoaded =
    util.isLoaded(order, "lines");

boolean customerLoaded =
    util.isLoaded(order, "customer");
```

### 24.1. Two different meanings

- `isLoaded(order)`: loaded state of the entity per JPA semantics.
- `isLoaded(order, "lines")`: whether the **`lines`** attribute has been loaded.

An entity can have its root/basic state loaded while `lines` remains unloaded.

### 24.2. Example observing before and after access

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

PersistenceUnitUtil util =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil();

System.out.println(
    "lines loaded before = " +
    util.isLoaded(order, "lines")
);

// Access collection to read data.
for (OrderLine line : order.getLines()) {
    System.out.println(line.getQuantity());
}

System.out.println(
    "lines loaded after = " +
    util.isLoaded(order, "lines")
);
```

With a provider deferring the collection as mapped, before access may print `false` and afterward `true`.

**However:** if a graph/fetch/cache loaded the collection early, the initial result may be `true`. Do not turn the example into a rigid assertion that LAZY **must** return `false` before access across all providers.

### 24.3. `isLoaded` must not be used to measure SQL counts

`isLoaded` reports state per the provider; it **does not report how many SELECTs fired**. Nor does it prove the object graph is transitively loaded to every depth.

To measure N+1 and query counts, use SQL logging, JDBC observability, or provider statistics.

### 24.4. Be careful with attribute names

`util.isLoaded(order, "lines")` uses the entity's **persistent property/attribute name**, not the SQL table/column name `order_lines` or getter name `getLines`.

### 24.5. Hibernate-specific checks

In Hibernate, you may see:

```java
org.hibernate.Hibernate.isInitialized(
    order.getLines()
);
```

or:

```java
org.hibernate.Hibernate.initialize(
    order.getLines()
);
```

These are Hibernate-specific APIs, not portable JPA. `Hibernate.initialize` requires an active session/context and may hit the DB. If the project prioritizes JPA portability, prefer designing fetch plans with JPQL/entity graphs and using standard APIs when possible.

---

## 25. Distinguishing "partially loaded" from "holding a proxy/reference"

A common pattern:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

Customer customer = order.getCustomer();
```

Three possibilities worth remembering:

1. Customer is already managed in the context → the reference may point to the existing entity.
2. Customer is not loaded yet, but the provider creates a proxy/reference by customer ID.
3. The provider decides to fetch Customer early → the entity is already loaded.

In the proxy case:

```java
customer.getId();        // May read ID from the proxy.
customer.getFullName();  // May trigger a SELECT.
```

Still, do not build correctness logic assuming `getId()` never queries or `getFullName()` always queries. Bytecode enhancement, inheritance, provider strategy, caching, and method implementations can change that.

### 25.1. A proxy is not an empty-data entity

A proxy/reference is how a provider represents an entity identity and lazy-initialization capability. It **does not mean** the real entity does not exist. If the ID does not exist, an error may appear when forcing state load.

### 25.2. `equals`/`hashCode` can have an impact

An implementation like:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof PurchaseOrder o)) return false;

    return Objects.equals(customer.getFullName(),
                          o.customer.getFullName());
}
```

is a risky design: equality can issue SQL, touch LAZY associations, cause N+1, or fail when detached.

For entities, base equality on a stable identity suited to the domain and lifecycle; do not blindly include collections or LAZY relationships in `equals`/`hashCode`.

---

## 26. Declaring EAGER can load early yet still produce N+1

Example:

```java
@ManyToOne(fetch = FetchType.EAGER)
@JoinColumn(name = "customer_id")
private Customer customer;
```

A query:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

A provider may execute:

```sql
SELECT ... FROM purchase_orders;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
```

to fulfill the EAGER requirement in a specific query scenario.

**Lesson:** `FetchType.EAGER` ensures the intent that data must be loaded per semantics, not an **optimal SQL shape**.

### 26.1. Optimizing EAGER still needs a query-level plan

If a screen always needs customer name, you can explicitly write:

```sql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
```

for mandatory associations. If orders without customers exist and must be kept, consider `LEFT JOIN FETCH`.

### 26.2. Why do many projects prefer LAZY for associations?

Because it reduces cases where **a simple query accidentally pulls in the entire graph**. Any use case needing data expresses that need via fetch join, entity graph, or projection.

Yet this is a **popular design principle**, not a rule that every relationship must be LAZY regardless of domain. Consider usage contracts and provider support, especially inverse one-to-one.

---

## 27. `@ElementCollection` relationships and access timing

Not every collection holds entities.

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "tag")
private Set<String> tags = new HashSet<>();
```

Accessing:

```java
product.getTags().contains("new");
```

may need to query the `product_tags` table.

Depending on whether the provider has contains/size optimizations, `contains` might not load the whole collection, or it might load all of it. You cannot infer exact SQL solely from the Java Collection API.

### 27.1. When only filtering by tag, use JPQL

Instead of loading thousands of Products and then:

```java
products.stream()
    .filter(p -> p.getTags().contains("new"))
    .toList();
```

consider:

```sql
SELECT DISTINCT p
FROM Product p
JOIN p.tags t
WHERE t = :tag
```

The query performs filtering in the DB, avoiding a loop touching the LAZY collection of every product.

### 27.2. Collection of embeddables

`@ElementCollection` can hold `@Embeddable` types. When the collection is loaded, the embeddable values come along; do not treat each embeddable as a managed entity with an independent primary key.

If an embeddable value contains relationships, fetching nested fields still depends on the corresponding mappings.

---

## 28. Fetch plans vary by application call path

One endpoint:

```text
GET /orders
  -> compact list
```

may only need:

```text
id, status, orderedAt
```

Another endpoint:

```text
GET /orders/101
  -> order detail
```

needs:

```text
order.customer.fullName
order.lines[*].product.name
order.lines[*].quantity
```

Both endpoints use the `PurchaseOrder` entity, yet **they should not share one fixed fetch plan loading the entire graph for both**.

### 28.1. Designing repositories per use case

Example API:

```java
interface OrderReadRepository {

    List<OrderSummary> findSummaries(int offset, int limit);

    PurchaseOrder findForDetails(Long orderId);

    List<OrderLineCount> countLinesByOrder();
}
```

- `findSummaries` uses a DTO projection.
- `findForDetails` uses an appropriate fetch plan.
- `countLinesByOrder` uses an aggregate query.

Do not provide only a single `findAll` method and let every caller traverse the object graph arbitrarily afterward.

### 28.2. The "fetch plan" is a contract between repository and caller

The repository must know which paths the caller will use to avoid:

- Detached LAZY failures.
- Unexpected N+1.
- Over-fetching data.
- Uncontrolled queries triggered from views/serializers.

Stating read needs clearly in method names, DTO types, or query specs helps teams review faster.

---

## 29. When does accessing LAZY not generate SQL?

Do not conclude "LAZY = a new SELECT on every getter."

For example, no new SQL is issued if:

- The association was already `JOIN FETCH`ed in the same query.
- An entity graph requested loading the association.
- The association was accessed and loaded in an earlier call.
- The related entity is already in the persistence context under the same ID.
- The provider serves the data from the second-level cache.
- The association is null and the provider determines that from the FK/mapping.
- The provider fetched early despite the LAZY mapping.
- The provider optimizes the operation without a separate query.
- Association data was populated into the parent/collection by another plan/provider extension.

### 29.1. Not every LAZY access loads the entire collection

For instance, `getLines().size()` in some providers with extra-lazy mode can run `COUNT(*)` to return the size without loading all OrderLine objects.

Similarly, `contains` may be optimized into an existence check. Such behaviors **are not general guarantees** of the JPA collection API; verify on your provider/version and test.

### 29.2. Not every EAGER access generates SQL at getter time

If the EAGER requirement was already handled during root loading, the getter simply reads memory.

The distinction is **when data is loaded** and **why it is loaded**, not merely the LAZY/EAGER keywords.

---

## 30. A hands-on lab observing SQL at each milestone

The goal is to see the difference between the initial query and association access.

### 30.1. Setting up data

In an isolated test database, create Customer, Products, and PurchaseOrders per the example entities.

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer an = new Customer("An");
    Customer binh = new Customer("Bình");

    Product keyboard = new Product(
        "Keyboard", new BigDecimal("900000.00")
    );
    Product mouse = new Product(
        "Mouse", new BigDecimal("300000.00")
    );
    Product monitor = new Product(
        "Monitor", new BigDecimal("3500000.00")
    );

    em.persist(an);
    em.persist(binh);
    em.persist(keyboard);
    em.persist(mouse);
    em.persist(monitor);

    PurchaseOrder first = new PurchaseOrder(
        an, "NEW", LocalDateTime.of(2026, 11, 1, 9, 0)
    );
    first.addLine(keyboard, 1);
    first.addLine(mouse, 2);

    PurchaseOrder second = new PurchaseOrder(
        an, "PAID", LocalDateTime.of(2026, 11, 2, 10, 30)
    );

    PurchaseOrder third = new PurchaseOrder(
        binh, "NEW", LocalDateTime.of(2026, 11, 3, 15, 45)
    );
    third.addLine(monitor, 1);

    // PurchaseOrder.lines CascadeType.PERSIST
    // persists new OrderLines along with the order.
    em.persist(first);
    em.persist(second);
    em.persist(third);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
} finally {
    em.close();
}
```

Note: the test uses freshly generated data, so IDs are not necessarily 101/102/103 as in the illustrative tables; those numbers were just examples to make reading SQL easier.

### 30.2. Open a fresh context to avoid an existing identity map

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PersistenceUnitUtil util =
        emf.getPersistenceUnitUtil();

    System.out.println("T0: before root query");

    List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        ORDER BY o.id
        """,
        PurchaseOrder.class
    ).getResultList();

    System.out.println("T1: after root query");

    for (PurchaseOrder order : orders) {
        System.out.println(
            "id=" + order.getId()
            + ", lines loaded="
            + util.isLoaded(order, "lines")
        );
    }

    System.out.println("T2: before accessing lines");

    for (PurchaseOrder order : orders) {
        System.out.println(
            order.getId()
            + " has lines=" + order.getLines().size()
        );
    }

    System.out.println("T3: after accessing lines");

    for (PurchaseOrder order : orders) {
        System.out.println(
            "id=" + order.getId()
            + ", lines loaded="
            + util.isLoaded(order, "lines")
        );
    }

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
} finally {
    em.close();
}
```

When observing the SQL log:

- Record the SQL from T0 to T1.
- Record the SQL between T1 and T2 (if any; `isLoaded` does not force fetching).
- Record the SQL from T2 to T3.
- Record loaded state before/after.

Do not set a rigid expectation of **strictly 1 + N SQL** because the provider may batch, cache, use extra-lazy count, fetch early, or follow another plan.

### 30.3. Second run with `LEFT JOIN FETCH`

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.id
    """,
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    // Lines were requested to be fetched by the query.
    System.out.println(order.getLines().size());
}
```

Compare SQL logs and returned row counts between the two approaches. Measuring in the same EntityManager right after the previous run means data may already be loaded, making the comparison unfair. Use a fresh context and proper cache configuration for each run.

---

## 31. Writing an integration test with `isLoaded`

A basic test verifying an explicit fetch requirement:

```java
@Test
void fetchJoinMakesLinesAvailableAfterDetach() {
    Long id = knownOrderId;
    PurchaseOrder order;

    EntityManager em = emf.createEntityManager();

    try {
        order = em.createQuery(
            """
            SELECT o
            FROM PurchaseOrder o
            LEFT JOIN FETCH o.lines
            WHERE o.id = :id
            """,
            PurchaseOrder.class
        )
        .setParameter("id", id)
        .getSingleResult();

        assertTrue(
            emf.getPersistenceUnitUtil()
                .isLoaded(order, "lines")
        );
    } finally {
        em.close();
    }

    // Collection was requested to be fetched before detaching.
    assertNotNull(order.getLines());
    assertFalse(order.getLines().isEmpty());
}
```

`knownOrderId` is a fixture ID of an order with at least one line; if the fixture has zero lines, `assertFalse(isEmpty())` would not be appropriate.

### 31.1. LAZY tests should avoid imposing guarantees the provider does not promise

A test:

```java
assertFalse(util.isLoaded(order, "customer"));
```

right after `em.find` can fail on a provider permitted to fetch the association early despite LAZY being declared.

If the test goal is **correct business semantics** and avoiding failures outside transactions, verify that needed attributes are loaded per the fetch plan or that DTOs return complete data.

If the test goal is **performance on a specific provider**, you can add query-count/loaded-state assertions for the chosen provider version, without describing them as mandatory standard JPA rules.

### 31.2. SQL count tests are integration tests, not plain unit tests

A unit test mocking `EntityManager` cannot prove when JDBC executes SQL.

Real verification requires:

- A real JPA provider.
- A suitable test database.
- A deterministic fixture.
- SQL logging or a query counter.
- Cache control.
- Accurate transaction/context boundaries.

---

## 32. Monitoring SQL counts via provider instrumentation

### 32.1. SQL logging

Enable SQL logging via provider configuration in dev/test environments to observe:

```text
T0  SELECT orders
T1  order.getId()
T2  SELECT order_lines WHERE order_id = ?
T3  SELECT products WHERE id = ?
```

Do not rely on overly detailed SQL logging in production if it risks exposing data or creating heavy overhead.

### 32.2. Hibernate Statistics (extension)

In a Hibernate project, you can use statistics:

```java
org.hibernate.SessionFactory sessionFactory =
    emf.unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics statistics =
    sessionFactory.getStatistics();

statistics.clear();

long before =
    statistics.getPrepareStatementCount();

// Execute the use case being measured.

long executedStatements =
    statistics.getPrepareStatementCount() - before;
```

For statistics to work properly, enable the corresponding metrics setting (e.g., `hibernate.generate_statistics`). Counters can be scoped to the `SessionFactory`, so parallel tests may affect measurements.

This is **Hibernate-specific**, not a portable JPA API.

### 32.3. JDBC-level metrics

You can measure round-trips using a datasource proxy or JDBC instrumentation/tracing in integration tests.

Advantage: observes actual SQL, including queries triggered by serializers or lazy collections, rather than looking only at an initial JPQL string.

### 32.4. Fewer SQL statements is not the ultimate goal

Beyond statement counts, also observe:

- SQL execution time.
- Number of rows and bytes returned.
- Entity graph size.
- Memory and garbage collection.
- Database lock/connection usage.
- Cache hits/misses.
- Total request latency.

A massive JOIN FETCH might issue only one SQL statement yet still be slow.

---

## 33. Handling lazy initialization errors at the right layer

When encountering:

```text
could not initialize proxy - no Session
```

do not apply a quick fix by changing:

```java
@OneToMany(fetch = FetchType.EAGER)
```

because it can make every query loading the parent load a large collection.

### 33.1. Ask which fields the use case needs

If the response only needs `customerName`, use a DTO query joining `Customer`.

If the response needs `lines`, use a fetch join or entity graph for the detail query.

If the response needs nested `lines.product.name`, declare an appropriate fetch path or DTO for Product.

### 23.2. Keep DTO mapping inside an intentional transaction

```java
@Transactional(readOnly = true)
public OrderDetailsDto getDetails(Long id) {
    PurchaseOrder order = repository.findForDetails(id);
    return mapper.toDto(order);
}
```

`findForDetails` must be designed to return the data the mapper needs, rather than letting the mapper accidentally cause N+1.

### 33.3. Do not use "open session everywhere" as a default fix

Techniques that open sessions in views, open temporary sessions, or allow lazy loading outside transactions may make the exception vanish while hidden query costs remain.

They may fit specific use cases, but understand consistency, connection usage, and layering clearly before enabling them.

---

## 34. Common mistakes when evaluating data loading timing

| Symptom | Possible cause | Resolution |
|---|---|---|
| `findAll()` is fast yet API is very slow | Serializer/service first traverses LAZY associations. | Measure full request; use DTO/query fetch plan per use case. |
| `getLines().size()` emits SQL | Collection unloaded; size needs data. | Aggregate query if only count needed; fetch when whole collection needed. |
| `getCustomer().getName()` emits SQL | To-one LAZY/proxy uninitialized. | DTO JOIN, fetch join, or graph when caller needs name. |
| No SQL seen when accessing LAZY | Association already loaded/cached or provider fetched early. | Check context/cache/query plan; do not assume it is wrong. |
| `@ManyToOne` auto-loads Customer without calling getter | Default is EAGER. | Mark LAZY when appropriate and verify provider. |
| `@OneToOne(fetch=LAZY)` still queries early | Inverse side/optional null detection/enhancement limits. | Evaluate mapping, enhancement, DTO, and provider behavior. |
| `@Basic(fetch=LAZY)` still SELECTs LOB | Provider did not defer basic lazy field. | Bytecode enhancement, split entity, or projection. |
| `@PostLoad` causes query spikes | Callback touches LAZY association. | Avoid traversing object graphs in lifecycle callbacks. |
| `toString()` slows down logging | Method reads collections or nested properties. | Log only ID/basic fields. |
| Returning entity as JSON causes N+1 | Serializer invokes getters across graph. | DTO response, fetch plan, and depth limits. |
| JSON serialization infinite loop | Bidirectional associations. | DTOs, serializer policies; do not return entire graph. |
| `LazyInitializationException` after controller | Context closed before LAZY access. | Fetch/project inside service boundary. |
| Inside same `EntityManager`, second `find` does not query | First-level cache returns managed instance. | Measure with fresh context if needed. |
| Test for `LAZY` sometimes shows loaded = true | LAZY is a hint; provider/cache/fetch graph. | Do not assert portable false; test guaranteed semantics. |
| `JOIN` does not prevent N+1 | Regular JOIN does not require initialization. | `JOIN FETCH`/entity graph/DTO. |
| `JOIN FETCH` omits orders without lines | Used INNER fetch join. | Use `LEFT JOIN FETCH`. |
| Page of 20 orders contains only a few roots | Collection fetch join multiplies SQL rows before pagination. | Paginate IDs then fetch. |
| Query fetching multiple collections returns too many rows | Cartesian multiplication across collections. | Fetch in parts, batch/DTO. |
| `EAGER` yet still N+1 | Provider uses secondary selects to satisfy EAGER. | Query-level fetch plan/DTO. |
| Re-accessing association still emits SQL in new context | First-level cache lives only in old context. | Understand boundaries; do not assume system-wide cache. |
| Association loaded yet `child.product` unloaded | Fetch covered only one level in the graph. | Specify needed nested paths. |
| `getReference` does not avoid SELECT | Accessing non-ID state or provider checks early. | Do not use `getReference` as a zero-query promise. |
| After `em.clear()`, cannot load LAZY | Entity is detached. | Load before detaching or re-query. |
| `merge` does not "unlock" whole LAZY graph | Merging state is not fetch-all. | Query per use case. |
| Counting lines in Java is very expensive | Loading many collections just to get size. | `COUNT` + `GROUP BY`/projection. |
| N+1 hidden in tests | Small fixture data, warm cache. | Many roots, fresh context, measure query counts. |
| Single request sees root and lines from different points in time | LAZY SQL ran later; isolation allowed changes. | Appropriate transaction/snapshot policy. |
| `@Transactional(readOnly=true)` does not solve N+1 | Transaction mode does not alter fetch plan. | Query-level fetch planning. |
| Optimizing down to one SQL made it slower | JOIN rows too large, high memory. | Measure rows/latency; batch fetch or DTO. |

---

## 35. Process for designing a fetch plan from attribute access needs

Instead of starting by toggling EAGER/LAZY annotations, proceed in order.

### Step 1 — List the attributes the caller actually uses

Example Order detail screen:

```text
o.id
o.status
o.orderedAt
o.customer.fullName
o.lines[*].quantity
o.lines[*].product.name
```

Do not use vague descriptions like "needs order and related stuff."

### Step 2 — Identify when the caller accesses them

- Right in the repository?
- Inside a service mapper?
- In the controller?
- Inside a JSON serializer?
- After the context closes?
- Inside a loop over thousands of entities?
- Inside a logger/`toString`?

This affects where SQL may execute.

### Step 3 — Choose the return shape

- **DTO** if read-only.
- **Entity** if managed lifecycle/domain methods are needed.
- **Aggregate** if only count/sum is needed.
- **Paged root IDs** if the result is a paginated list.

### Step 4 — Choose the fetch tool

- `JOIN FETCH` if the association is needed and graph size fits.
- Entity graph if fetch paths need reuse per use case.
- Batch/subselect fetch if lazy associations are accessed in groups and the provider supports it.
- Query projection if only a few fields are needed.
- Stepped queries if pagination + collections are needed.

### Step 5 — Specify the transaction/context boundary

Do not let request success depend accidentally on whether the serializer still has an open session.

### Step 6 — Measure SQL and rows

Measure at:

```text
root query
  -> service mapping
  -> nested properties
  -> serialization
```

Do not measure only the repository method.

### Step 7 — Test with uneven data

Fixtures should include:

- Orders with no lines.
- Orders with a single line.
- Orders with many lines.
- Multiple orders sharing the same Product.
- Multiple orders for the same Customer.
- Null optional relationships (in models with optional associations).
- A data page containing a root with many children.

That way, N+1, duplicate roots, LEFT/INNER fetch differences, and detached failures surface easily.

---

## 36. Practice exercises with solutions

### Exercise 1 — Accessing a basic field

**Problem:** Query `SELECT o FROM PurchaseOrder o`, then call `o.getStatus()`. If `status` is an already-loaded EAGER basic field, must a new SELECT run?

**Solution:** No. Normally the getter reads already-present state. Still, code instrumentation should distinguish the earlier root query SQL from any other provider-triggered fetch.

### Exercise 2 — Why can `getLines().size()` emit SQL?

**Solution:** Because size depends on an unloaded collection. The provider may load the collection or use a dedicated COUNT optimization. You cannot deduce one fixed SQL shape from JPA annotations alone.

### Exercise 3 — Two orders without lines disappeared after a query

**Query:**

```sql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.lines
```

**Solution:** An INNER FETCH JOIN keeps only orders with a join match; use `LEFT JOIN FETCH` if orders with empty collections are needed too.

### Exercise 4 — Service returns entity, controller reads lines after context closes

**Solution:** Risk of lazy initialization failure. Query/fetch needed data within the service boundary and map to a DTO, or manage context/transaction properly; do not fix by defaulting all relations to EAGER.

### Exercise 5 — Only need customer name for 500 orders

**Solution:** Use a projection:

```sql
SELECT NEW com.example.fetch.OrderSummary(
    o.id, o.status, c.fullName
)
FROM PurchaseOrder o
JOIN o.customer c
```

Avoid iterating 500 orders and lazy-loading customer names in Java if the entity graph is not needed.

### Exercise 6 — Only need the line count per order

**Solution:**

```sql
SELECT o.id, COUNT(l)
FROM PurchaseOrder o
LEFT JOIN o.lines l
GROUP BY o.id
```

For an order with no lines, `COUNT(l)` returns 0. If only the count is needed, do not initialize the entire collection.

### Exercise 7 — Already JOINed, yet the collection is still LAZY

**Query:**

```sql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity > 2
```

**Solution:** Regular JOIN is for filtering, not a fetch declaration. To fetch the collection, use a query-level fetch plan, without arbitrarily filtering a `JOIN FETCH` to cause a partial collection.

### Exercise 8 — EAGER to-one still emits multiple SQLs

**Solution:** EAGER requires loading the association; it does not specify SQL JOIN counts. The provider can use secondary queries; use fetch join/graph/projection when the use case needs a better SQL shape.

### Exercise 9 — `@Basic(fetch=LAZY)` on a LOB does not work

**Solution:** LAZY basic fields are a hint and may need bytecode enhancement. If omitting the LOB in list views is mandatory, use a scalar/DTO projection or split the LOB into a separate entity/table.

### Exercise 10 — Same getter code runs fast in tests, slow in production

**Solution:** Tests have small data and warm caches, whereas production has many roots and cold caches. Measure query counts/rows per use case with a fresh context and adequately sized fixtures.

### Exercise 11 — Two requests for the same order produce different SQL

**Solution:** One request fetched the association via an entity graph or had a cache entry while the other did not; or transaction/context/provider plans differed. Look not only at entity annotations, but also at **the query and access environment**.

### Exercise 12 — `@PostLoad` on root causes collection loading

**Solution:** A root callback can access a LAZY field and trigger SQL. Callbacks are not the right place to traverse relationships if you want explicit control over fetch plans.

### Exercise 13 — Wanting to paginate orders along with lines

**Solution:** Select page IDs first; then fetch lines for the page roots. Do not mechanically paginate a collection fetch join directly.

### Exercise 14 — An order loaded `lines`; is `product.name` guaranteed readable after detach?

**Solution:** No. `lines` being loaded only means the collection is loaded; `line.product` can still be LAZY. Fetch the nested path or use a DTO.

### Exercise 15 — Can `PersistenceUnitUtil.isLoaded` prove zero SQL ran?

**Solution:** No. It observes loaded state. Data may have been loaded from cache without SQL, or loaded by an earlier query. Use instrumentation to measure SQL.

### Exercise 16 — Can accessing LAZY at different times observe different data?

**Solution:** Possibly, if SELECTs run at different times and transaction isolation permits seeing newly committed writes. Fetch plans and transaction consistency must be designed together.

---

## 37. Self-check questions

**1. Does LAZY mean every association getter always issues a separate SELECT?**

No. The getter may return a wrapper/reference, data may already be loaded/cached, or the provider may use another strategy.

**2. Does EAGER mean a single SQL `JOIN` statement?**

No. The provider can use secondary selects.

**3. What does `@ManyToOne` default to?**

EAGER.

**4. What does `@OneToMany` default to?**

LAZY.

**5. Does `@Basic(fetch=LAZY)` guarantee the LOB is not read in the first SELECT?**

Not absolutely; LAZY basic is a hint depending on provider/enhancement.

**6. Why does a loop calling `getLines()` cause N+1?**

Each root with an unloaded LAZY collection can trigger a separate SELECT on first use.

**7. How do `JOIN o.lines` and `JOIN FETCH o.lines` differ?**

JOIN creates a join for filtering/projection; JOIN FETCH requests loading the association.

**8. To keep orders that have no lines, which fetch join type should you choose?**

LEFT JOIN FETCH.

**9. Why not JOIN FETCH every collection?**

It can multiply SQL rows, complicate pagination, consume memory, and load more data than needed.

**10. When is a DTO the simplest fetch-timing solution?**

When the caller needs only a few scalar fields and does not need a managed entity graph.

**11. Does `em.close()` erase already-loaded data from the Java object?**

No. Already-loaded data can remain on the object; however, unloaded parts cannot by default be fetched through the closed context.

**12. Why can a detached order that already has `lines` still fail when reading product name?**

Each line's nested `product` association may still be unloaded.

**13. Does `getReference()` always avoid issuing SQL?**

There is no absolute guarantee on load timing or existence checks.

**14. Does `@PostLoad` mean all associations are loaded?**

No. It is an entity-load lifecycle callback, not an event meaning the entire graph is loaded.

**15. What does `PersistenceUnitUtil.isLoaded(order,"lines")` check?**

The loaded state of the `lines` attribute according to JPA/provider.

**16. Can `isLoaded` be used to count SQL statements?**

No.

**17. When is `refresh` useful?**

When needing to reload the state of a managed entity; however, it can overwrite pending local changes and is subject to its own fetch/transaction semantics.

**18. Does `clear` make managed entities detached?**

Yes. Do not use it casually when unflushed changes exist.

**19. Does Spring `@Transactional(readOnly=true)` automatically fetch LAZY collections?**

No.

**20. Does OSIV automatically solve N+1?**

No. It can let lazy SQL run in the view layer and hide the problem.

**21. If only counting children, should you initialize the collection or use an aggregate?**

Usually use a `COUNT` query when only the count is needed, unless the collection already needs loading for another purpose and the cost is acceptable.

**22. What scope does the first-level cache belong to?**

The persistence context/EntityManager, not the entire application.

**23. How does LAZY loading affect snapshot consistency?**

An association may be loaded by a SELECT after the root query, and isolation determines what data is seen.

**24. Does a JOIN FETCH query guarantee the entire graph is complete?**

No. It only requests fetching the paths specified by the query; other nested associations may remain LAZY.

**25. Why should you measure SQL in the serializer as well?**

Because the serializer can invoke getters for the first time and trigger extra queries or detached errors.

---

## 38. Summary: attribute access is part of the fetch plan

In JPA, the mere existence of an entity as a Java object **does not guarantee all related data has been loaded**.

How the application accesses attributes after a query largely decides when LAZY associations are initialized:

```text
Root query
   |
   +-- needed basic fields        -> usually loaded
   |
   +-- LAZY to-one                -> may be a proxy/reference
   |
   +-- LAZY collections           -> may be uninitialized
   |
   +-- getCustomer().getName()    -> may load Customer
   |
   +-- getLines().iterator()      -> may load Lines
   |
   +-- line.getProduct().getName()-> may load Product
```

### Principles to remember

1. **Fetch mapping and fetch timing are distinct.** `LAZY` usually defers loading until needed, yet is a hint in specification-defined cases; `EAGER` does not promise an optimal SQL count.
2. **Attribute access timing occurs in any layer calling getters**: services, mappers, loggers, serializers, callbacks, or debuggers.
3. **An open persistence context and loaded state decide whether more data can be loaded.** Detached entities with unloaded LAZY associations can fail.
4. **N+1 commonly appears when iterating many root entities and touching unloaded associations.** Measure the entire use case, not just the root query.
5. **JOIN FETCH/entity graphs/projections are tools to state data needs explicitly.** Choose per use case; do not mechanically mark every relationship EAGER.
6. **Loading a collection does not mean loading nested associations**, so specify all paths required for the response.
7. **Fetching multiple collections and pagination require care** because JOINs multiply SQL rows; consider paginating root IDs first.
8. **Caching changes whether SQL is issued**, but does not replace understanding loaded state and fetch plans.
9. **Late LAZY SELECTs can affect consistency**, because they may be database reads at a different time than the root query.
10. **Designing APIs/repositories around the data callers actually access** eliminates most hidden SQL and detached errors.

Question to ask when reviewing a screen:

> **Which attribute paths will the caller read, at what point will it read them, and does the query ensure required data is loaded before the persistence context is no longer available?**

If you can answer all three parts, you can intentionally choose fetch plans, predict SQL costs, and avoid both **N+1** and **`LazyInitializationException`** without turning every association EAGER.

### References

- [Jakarta Persistence — Official Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence 3.1 — Full Specification](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)
- [Jakarta Persistence 3.2 — Full Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html)
- [Jakarta Persistence API — `FetchType`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/fetchtype)
- [Jakarta Persistence API — `PersistenceUnitUtil`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/persistenceunitutil)
- [Jakarta Persistence API — `EntityGraph`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitygraph)
- [Jakarta Persistence API — `EntityManager`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitymanager)
- [Hibernate ORM User Guide — fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
