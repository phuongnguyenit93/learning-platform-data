# Distinguishing Eager and Lazy Loading at the Mapping Level in JPA

In an application using **Jakarta Persistence (JPA)**, calling `EntityManager.find()` or executing a query that returns an entity does not mean that all information related to that entity is loaded from the database immediately. An object can reference a customer, a category, order lines, and many other collections. If all relationships are always loaded, a simple operation can pull in thousands of unnecessary records. If all data is deferred, the application can generate many extra SQL statements or fail when accessing relationships after the persistence context has closed.

JPA lets you control **when an attribute or association is requested to be loaded** using `FetchType.EAGER` and `FetchType.LAZY` at the mapping declaration level:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
~~~

And another mapping:

~~~java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
~~~

These two approaches have **different meanings for the fetch plan**, but they cannot be simplified to "EAGER = one SQL JOIN" and "LAZY = always only one SQL". JPA decides **what data needs to be loaded**, while the exact number of SQL statements, JOINs, batching, caching, and SQL execution timing depend on the query, persistence context, provider, and configuration.

This lesson clarifies:

- The practical meaning of `EAGER`, `LAZY`, and the **defaults** on each mapping type.
- The relationship between **fetch timing** (when data is loaded) and **fetch strategy** (JOIN, secondary SELECT, batch).
- How to-one proxies, lazy collections, and basic attributes work, along with portability limitations.
- Interactions with transactions, managed/detached state, serialization, `LazyInitializationException`, and N+1 queries.
- How to choose sensible default mappings and then tune the fetch plan per use case with `JOIN FETCH`, entity graphs, and DTO projections.
- How to observe, test, and optimize data loading in real-world projects.

## 1. Why does the fetch plan matter?

Suppose an e-commerce application has:

~~~text
Customer ──────< PurchaseOrder ──────< OrderLine >────── Product >──── Category
  1                    N               1     N             1              1
~~~

A screen that only lists:

~~~text
Order ID | Order Date | Status
~~~

does not need to load the Customer, all OrderLines, Products, and Categories immediately. However, an order detail screen does need the customer name, each order line, and the SKU.

If mappings are always EAGER:

~~~text
Find 100 orders
    |
    +-- Load 100 Customers or many associations
    |
    +-- Load hundreds of OrderLines
    |
    +-- Load corresponding Products and Categories
    |
    v
SQL, memory, I/O, and serialization costs increase
~~~

If mappings are LAZY but the service does not design appropriate queries:

~~~text
SELECT 100 orders
    |
    v
Loop calling getCustomer().getName()
    |
    +-- SQL to load Customer 1
    +-- SQL to load Customer 2
    +-- ...
    +-- SQL to load Customer N
    |
    v
N+1 queries and high latency
~~~

Therefore, **loading the right data, at the right time, and the right number of times** is a design problem. Mapping annotations provide the default policy; queries and services decide the data needed for a specific use case.

## 2. Three concepts that must be separated

| Concept | Question | Examples |
| --- | --- | --- |
| **Fetch timing** | Is the association requested to load immediately or allowed to be deferred? | `FetchType.EAGER`, `FetchType.LAZY` |
| **Fetch strategy** | What SQL does the provider use to retrieve the data? | Single-query JOIN, secondary SELECT, batch select |
| **Fetch plan** | Which attributes/associations does this use case need? | Mapping defaults, `JOIN FETCH`, entity graph |

### EAGER does not mean JOIN

~~~java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
~~~

The provider can load Customer:

1. By JOINing in the SQL query that loads PurchaseOrder.
2. By a second SELECT based on `customer_id`.
3. Through an entity already managed in the persistence context or cache when appropriate.

The purpose of EAGER is to **ensure the attribute/association is eagerly fetched according to JPA rules**, not to guarantee a fixed number of SQL round-trips.

### LAZY does not mean "definitely not loaded"

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

LAZY is a **hint** that the data can be loaded when needed. The provider can proactively load it in some situations—for example, when a query already fetch-joins the association, an entity graph requests loading it, the implementation does not support deferring that attribute, or the data is already available.

**First takeaway:** `FetchType` describes a **loading policy**, not a direct command for "JOIN vs. SELECT", nor a measure of the number of SQL statements.

## 3. FetchType in Jakarta Persistence

The two values of the enum:

~~~java
import jakarta.persistence.FetchType;

FetchType.EAGER;
FetchType.LAZY;
~~~

### FetchType.EAGER

This is a **requirement to load immediately** for the attribute/association within the applicable specification scope. When the application receives the entity in the appropriate state, data declared EAGER must be available according to fetch semantics.

However, EAGER does not guarantee:

- Using a single SQL statement.
- Using JOIN instead of a secondary SELECT.
- Not hitting the cache.
- Loading other associations that the EAGER association indirectly references to an infinite depth.
- Improving performance for every use case.

### FetchType.LAZY

This is a **hint for deferred loading**; the provider is allowed not to load the data of the attribute/association immediately until the application needs it. The quality and level of LAZY support differ across collections, to-one associations, and basic attributes.

LAZY does not guarantee:

- Always returning a proxy.
- Always issuing a SELECT when calling the getter.
- That every provider can defer every to-one or basic field.
- That accessing it after the EntityManager closes will still work.
- Automatically avoiding N+1 queries.

### The same entity can mix both fetch types

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;

@Basic(fetch = FetchType.EAGER)
private String referenceCode;
~~~

These annotations only declare **the individual policy for each attribute**; they do not switch the entire entity into a single EAGER or LAZY mode.

## 4. Table of default fetch types at the mapping level

This is crucial knowledge when reading an entity that does not declare `fetch = ...`.

| Annotation | Default | Nature |
| --- | --- | --- |
| `@Basic` | **EAGER** | Basic field |
| `@ManyToOne` | **EAGER** | To-one association |
| `@OneToOne` | **EAGER** | To-one association |
| `@OneToMany` | **LAZY** | To-many collection |
| `@ManyToMany` | **LAZY** | To-many collection |
| `@ElementCollection` | **LAZY** | Collection of basic/embeddable values |

Example:

~~~java
@ManyToOne
private Customer customer; // Default is EAGER.

@OneToMany(mappedBy = "order")
private List<OrderLine> lines; // Default is LAZY.
~~~

Looking at two associations that both omit `fetch` and concluding they behave the same way is **wrong**.

### @Id, @Version, and @Transient

Primary keys and versions serve to identify/manage entity state; they are not treated as associations that can default to LAZY in the way `@ManyToOne` or `@OneToMany` do. A `@Transient` attribute is not persisted by JPA to the database, so there is no question of "when does JPA fetch it from the DB?" under the persistent attribute mechanism.

### @Lob and @Basic(fetch = LAZY)

A large field:

~~~java
@Lob
@Basic(fetch = FetchType.LAZY)
private String fullDescription;
~~~

does not mean JPA guarantees the CLOB/text will always be loaded only when calling the getter. Lazy basic attributes may require bytecode enhancement or special provider support. **LAZY on a basic field should only be treated as a conditional optimization that must be verified**.

## 5. Running entity model

We use an e-commerce application with these relationships:

~~~text
Customer
    id
    name
    email
       |
       | 1
       |
       | N
PurchaseOrder
    id
    placedAt
    status
    customer_id
       |
       | 1
       |
       | N
OrderLine
    id
    quantity
    order_id
    product_id
       |
       | N
       |
       | 1
Product
    id
    sku
    name
    price
    category_id
       |
       | N
       |
       | 1
Category
    id
    code
    name
~~~

Common read requirements:

- **Order list:** needs only Order ID, date, and status.
- **Order details:** needs Customer name and the list of OrderLines.
- **Shipping manifest:** needs Order ID, Customer name, Product SKU, and quantity.
- **Product catalog:** needs Product name and Category code.
- **Analytics:** may only need COUNT/SUM, without loading any full entity graph.

The same mapping serves different loading requirements. That is why mapping defaults and query-level fetch plans must be designed separately.

## 6. The Customer entity

~~~java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.FetchType;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160)
    private String name;

    @Column(nullable = false, unique = true)
    private String email;

    @OneToMany(
        mappedBy = "customer",
        fetch = FetchType.LAZY
    )
    private List<PurchaseOrder> orders =
        new ArrayList<>();

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public List<PurchaseOrder> getOrders() {
        return orders;
    }
}
~~~

`orders` is a collection-valued association. In JPA, `@OneToMany` defaults to LAZY; here it is written explicitly so the reader can see the choice.

When loading a Customer just to read their name, there is no need to load every PurchaseOrder of that Customer. For a customer with thousands of orders, an EAGER collection can cause massive data loads or generate many SQL statements.

## 7. The PurchaseOrder entity with two LAZY associations

~~~java
package com.example.shop;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 30)
    private OrderStatus status;

    @ManyToOne(
        fetch = FetchType.LAZY,
        optional = false
    )
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY,
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines =
        new ArrayList<>();

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public Instant getPlacedAt() {
        return placedAt;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }
}
~~~

Enum:

~~~java
package com.example.shop;

public enum OrderStatus {
    PENDING,
    PAID,
    SHIPPED,
    CANCELLED
}
~~~

### Points to keep separate

- `customer` is a **many-to-one** relationship whose JPA default is EAGER, but here **LAZY is chosen explicitly**.
- `lines` is a **one-to-many** relationship, which defaults to LAZY and is still declared LAZY.
- `cascade = CascadeType.ALL` controls **propagation of lifecycle operations** such as persist/remove; it does not control fetch timing.
- `orphanRemoval = true` controls handling elements removed from the owning relationship; it **does not mean eager loading**.
- `optional = false` describes a required relationship at the JPA level; `@JoinColumn(nullable=false)` targets the SQL column FK constraint and does not decide EAGER/LAZY.

**Do not confuse `CascadeType.ALL` with "load all data."** These two attributes solve different problems.

## 8. The OrderLine entity

~~~java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private int quantity;

    @ManyToOne(
        fetch = FetchType.LAZY,
        optional = false
    )
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(
        fetch = FetchType.LAZY,
        optional = false
    )
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    protected OrderLine() {
    }

    public Long getId() {
        return id;
    }

    public int getQuantity() {
        return quantity;
    }

    public Product getProduct() {
        return product;
    }

    public void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

Here:

- Loading an OrderLine does not necessarily load the PurchaseOrder back-reference.
- Loading an OrderLine does not necessarily load the full Product.
- When the application needs the Product SKU, it must ensure Product is loaded in an appropriate fetch plan or accessed while the persistence context is still active.

## 9. The Product and Category entities

~~~java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal price;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public Category getCategory() {
        return category;
    }
}
~~~

~~~java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.FetchType;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String name;

    @OneToMany(
        mappedBy = "category",
        fetch = FetchType.LAZY
    )
    private List<Product> products =
        new ArrayList<>();

    protected Category() {
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getName() {
        return name;
    }

    public List<Product> getProducts() {
        return products;
    }
}
~~~

Looking at both directions of the same relationship:

~~~text
Product.category -> ManyToOne(fetch=LAZY)
Category.products -> OneToMany(fetch=LAZY)
~~~

**The fetch type is declared per side of the association.** It is not required to be symmetric. If `Product.category` is EAGER, that does not imply `Category.products` is also EAGER. The two controls serve two different access paths.

## 10. EAGER on @ManyToOne: an easily overlooked default

Consider a mapping that omits `fetch`:

~~~java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

JPA treats it as equivalent to:

~~~java
@ManyToOne(fetch = FetchType.EAGER)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

If you query:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
~~~

then the provider must satisfy the EAGER requirement for Customer, but it may use:

~~~sql
SELECT ... FROM purchase_orders;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
-- May continue for many other customer_ids.
~~~

**EAGER does not equate to a single JOIN.** Even if Java code never calls `getCustomer()`, having an EAGER association can force the provider to fetch extra data to finish loading Order.

### Is there always an extra SELECT per Order?

No. If 100 Orders reference 5 Customers, the identity map/cache or batch fetching can reduce the number of queries. The provider can also choose a JOIN. N+1 is a **risk**, not a guaranteed formula for every query.

### When should you change the default?

For entities frequently queried across many screens, a common choice is to explicitly declare `fetch = FetchType.LAZY` for `@ManyToOne` associations that are not needed in every case, and then fetch per use case. However, always verify the provider/bytecode configuration's support for lazy to-one loading.

## 11. EAGER on @OneToOne: special considerations

`@OneToOne` also defaults to EAGER:

~~~java
@OneToOne
private UserProfile profile;
~~~

Equivalent policy:

~~~java
@OneToOne(fetch = FetchType.EAGER)
private UserProfile profile;
~~~

A User entity might only need `email`, not the entire UserProfile. For profiles with large data, EAGER can cause unnecessary I/O.

Switching to:

~~~java
@OneToOne(
    mappedBy = "user",
    fetch = FetchType.LAZY
)
private UserProfile profile;
~~~

may **not be as simple** as switching a collection to LAZY. Especially on the inverse `mappedBy` side and nullable associations, the provider may have to query to know **whether a profile exists** before returning the object, or require bytecode enhancement to defer it.

### Owning side and inverse side

Suppose:

~~~java
// UserProfile is the side owning the FK.
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "user_id")
private User user;
~~~

In a one-to-one mapping, FK placement, optionality, shared primary keys (`@MapsId`), and how the provider implements proxies affect LAZY capability.

There is no portable rule that "adding LAZY to OneToOne always prevents queries until accessed." **Measure the SQL and test on the right side of the association.**

## 12. LAZY on collections: typical behavior

With:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
~~~

a common scenario:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

// May have only fetched purchase_orders so far.

List<OrderLine> lines = order.getLines();

// Depending on the provider, only a collection wrapper is returned.
// Accessing its contents usually triggers loading:
for (OrderLine line : lines) {
    System.out.println(line.getQuantity());
}
~~~

The provider can use a lazy collection wrapper containing the owner entity info and retrieval strategy. **Getting the collection reference** does not necessarily load the elements; iterating over it usually causes SQL to be issued if not already loaded.

### Operations that can trigger lazy loading

- `iterator()`, `forEach(...)`, `stream()`.
- `size()`, `isEmpty()`, or `contains(...)` in many providers/configurations.
- Accessing elements by index.
- `toArray()`, `toString()`, deep logging.
- JSON serialization or object mapping frameworks reading the entire collection.

**Do not assume `size()` always runs only a cheap COUNT query.** Some extensions like Hibernate extra-lazy can optimize it individually; that is not a general JPA guarantee.

## 13. LAZY on to-one: proxies and bytecode enhancement

With:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

the provider may know the Order's foreign key `customer_id` without having the entire Customer yet:

~~~text
PurchaseOrder#100
   customer_id = 7
   |
   v
Customer reference/proxy with identity 7
   |
   +-- getName() -> may need to SELECT Customer#7
~~~

A proxy is an object representing an entity with a known identity, whose attribute data can be fetched later. In some models, the provider can use bytecode enhancement instead of a traditional proxy subclass.

### Do not write code that depends on the proxy class name

For example:

~~~java
customer.getClass() == Customer.class
~~~

may evaluate to false when the object is a Hibernate proxy subclass. Design business logic around entity identity, type semantics, and provider-recommended APIs if you truly need to identify the underlying class.

### Does calling the ID getter require SQL?

Some providers/proxies can return the identifier without initializing the entire entity. However, do not treat "`customer.getId()` definitely does not issue a SELECT" as a portable guarantee across all to-one kinds and implementations. If you only need `customerId` in a list, a path/id query projection is clearer.

### Practical limitations

- The provider must know the identity or use an appropriate instrumentation mechanism.
- Final entities, final methods, or certain bytecode structures can restrict proxy subclasses depending on the provider.
- The inverse side of a `@OneToOne` to-one association may require a query to determine nullability.
- A detached entity cannot by default fetch new data from a closed context.

Especially with LAZY to-one, **verifying in the real build environment** matters more than just reading annotations.

## 14. @Basic(fetch = LAZY): large fields and portability limits

Suppose Product has a large HTML description:

~~~java
@Lob
@Basic(fetch = FetchType.LAZY)
@Column(name = "full_description")
private String fullDescription;
~~~

The goal is for the catalog page to fetch only id/sku/name/price, while the large description is only loaded on the detail page. However, JPA defines LAZY for basic fields as a **hint**, and some providers need bytecode enhancement to know when the field is read.

### A surprising situation

~~~java
Product product = em.find(Product.class, id);
// Despite @Basic(fetch=LAZY), the SQL may still select full_description.
~~~

Without enhancement or provider support for lazy basic attributes on that mapping, the column may be loaded immediately.

### Alternative design approaches

1. **DTO projection** selecting only the columns needed for the list.
2. Splitting the very large description into a separate entity like `ProductContent` and using an appropriate association.
3. Using provider-supported bytecode enhancement to support lazy basic attributes.
4. Designing queries that access LOBs separately from list-page queries.

### Splitting entities does not guarantee OneToOne LAZY

If you use:

~~~java
@OneToOne(fetch = FetchType.LAZY)
private ProductContent content;
~~~

you still need to check the one-to-one lazy limitations discussed above. Sometimes designing a DTO query for the content ID or using a separate repository query is easier to control.

## 15. LAZY on @ManyToMany and @ElementCollection

### Many-to-many

For example, a Product has many Tags:

~~~java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
~~~

`@ManyToMany` defaults to LAZY. A Product list query does not need to automatically load all Tags. When iterating `product.getTags()`, the provider can load the collection via the join table.

With many Products and many Tags per Product, the N+1 risk still exists if code iterates over tags in a loop.

### ElementCollection

For example, a Product has a set of String keywords:

~~~java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "product_keywords",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "keyword")
private Set<String> keywords = new HashSet<>();
~~~

`@ElementCollection` also defaults to LAZY. However, the elements of an element collection are basic/embeddable values, **not entities with independent identity** like Tag.

### Do not mix fetch with cascade

Many-to-many can have its own cascade configuration, but cascade and fetch remain two independent axes. Similarly, an element collection is managed along with its owner entity, yet loading the collection does not imply that persist/update on the owner has occurred.

## 16. LAZY, EAGER, and the persistence context lifecycle

While the `EntityManager` is open and the entity is managed, the provider can lazy-load associations via supported mechanisms. Once the context closes or the entity is detached, unloaded data may no longer have a path to access the database.

~~~text
Active Transaction / Persistence Context
    |
    +-- SELECT Order
    |      lines: not yet loaded
    |
    +-- order.getLines().iterator()
    |      -> provider may SELECT OrderLine
    |
    +-- DTO built from needed data
    |
    v
close EntityManager / detach
    |
    +-- Accessing already-loaded fields: usually still has data in the object
    |
    +-- Accessing unloaded LAZY fields:
           not guaranteed to be able to load more
~~~

### LAZY does not imply an active transaction

An open EntityManager without an active write transaction may still allow lazy reads depending on the provider and configuration. **Do not rely on that behavior as a business contract.** Designing data reads inside a clear transaction/boundary and converting to DTOs is easier to control.

### Detached entity

~~~java
PurchaseOrder order = em.find(
    PurchaseOrder.class, id);

em.detach(order);
// Or em.close(), or em.clear().

order.getLines().size(); // May fail if lines have not been loaded.
~~~

Calling `detach()` does not automatically fetch all LAZY associations. Detached only means the entity is no longer managed by the persistence context.

## 17. LazyInitializationException: a Hibernate-specific error

A familiar example:

~~~java
public PurchaseOrder loadOrder(Long id) {
    EntityManager em = emf.createEntityManager();
    try {
        return em.find(PurchaseOrder.class, id);
    } finally {
        em.close();
    }
}

// Outside the service:
PurchaseOrder order = loadOrder(100L);
int lineCount = order.getLines().size();
~~~

If the collection is uninitialized and Hibernate no longer has an active session, you may encounter:

~~~text
org.hibernate.LazyInitializationException:
failed to lazily initialize a collection ...
~~~

**`LazyInitializationException` is a Hibernate exception, not a standard exception applying to all JPA providers.** Other providers may have different exceptions/behaviors; in some cases the association was already loaded earlier, so no error occurs.

### Do not fix this by simply changing every relationship to EAGER

Changing:

~~~java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
~~~

may hide the error when returning a single Order, but it causes massive data loading in every other query—even N+1 or cartesian products when multiple collections are fetched.

The sustainable solution is to **determine the data the use case needs, fetch it before exiting the boundary, and return an appropriate DTO**.

## 18. Why does EAGER not solve N+1?

Suppose the mapping is:

~~~java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
~~~

Query:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    PurchaseOrder.class)
  .setParameter("status", OrderStatus.PAID)
  .getResultList();
~~~

JPA only requires Customer to be eagerly fetched. A provider may execute:

~~~sql
SELECT o.* FROM purchase_orders o WHERE o.status = 'PAID';
SELECT c.* FROM customers c WHERE c.id = ?;
SELECT c.* FROM customers c WHERE c.id = ?;
-- ...
~~~

With one root query plus multiple secondary SELECTs, this is an **N+1** pattern in terms of round-trips.

### N+1 also happens with LAZY

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

If the code does:

~~~java
for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

then each unloaded Customer can trigger a secondary SELECT.

### Conclusion

| Mapping | Can cause N+1? | When? |
| --- | --- | --- |
| To-one EAGER | Yes | Provider chooses secondary SELECTs to satisfy EAGER |
| To-one LAZY | Yes | Code accesses the relationship across many root entities |
| To-many LAZY | Yes | Iterating the collection of many root entities |
| To-many EAGER | Yes or even costlier | Provider loads multiple collections and graphs on root queries |

**LAZY/EAGER is not an N+1 on/off switch.** You must choose a fetch plan per use case and inspect the actual SQL.

## 19. Counting SQL statements: do not just look at annotations

For example, fetching 100 PurchaseOrders and displaying the Customer name:

~~~java
List<PurchaseOrder> orders = findOrders();
for (PurchaseOrder order : orders) {
    render(order.getCustomer().getName());
}
~~~

A possible scenario is:

~~~text
1 SELECT for the Order list
N SELECTs to fetch distinct Customers
--------------------------------
~1 + N SELECTs
~~~

However, **N does not necessarily equal 100**:

- Multiple Orders may point to the same Customer, so the identity map enables reuse.
- The Customer might already be managed beforehand.
- The second-level cache may serve data when enabled and valid.
- The provider may use batch fetching or JOINs.
- The query may use an entity graph to preload Customer.

Therefore, a performance report that merely says "LAZY causes N+1" without actual SQL statistics is insufficient. Measure **statement counts, round-trips, DB time, result size, and the number of materialized entities/collections**.

## 20. First-level cache is not a lazy fetch plan

The persistence context is an identity map keyed by entity class and primary key. Within the same context:

~~~java
Customer a = em.find(Customer.class, 7L);
Customer b = em.find(Customer.class, 7L);

System.out.println(a == b); // true
~~~

Yet a list of PurchaseOrders:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
~~~

does not mean JPA has loaded every Customer/OrderLine just because Order is managed. The identity map **identifies and reuses already-loaded entities**; it does not itself define which associations will be fetched.

### Second-level cache differs from first-level cache

The second-level cache spans beyond a single persistence context and depends on the provider/configuration. It can reduce SQL when accessing the same Customer, but it cannot fix a design that loads an overly large graph or runs a row-multiplying join query.

### Query cache differs from entity cache

Some providers have a query cache. It can retain query result info under its own policies, which does not mean every LAZY collection is initialized or data is always fresh. Do not use caching as a substitute for a semantically clear fetch plan.

## 21. Mapping-level fetch vs. query-level fetch plan

A mapping should generally reflect the **common default**:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
~~~

Yet two different use cases have different needs:

~~~text
Order list:
  Order.id, Order.placedAt, Order.status
  -> No need to load Customer and lines.

Order details:
  Order, Customer, lines, SKU of each Product
  -> Needs a fetch plan tailored for this specific access path.
~~~

If you rely solely on LAZY mappings, the detail service may issue many queries. If you switch mappings to EAGER for the detail screen, the list service pays an unnecessary cost.

**Recommended strategy:** keep mapping defaults lean, and let query-level fetch plans express specific read use cases.

Tools available:

- `JOIN FETCH` in JPQL.
- Entity graphs via `@NamedEntityGraph` or `EntityManager.createEntityGraph()`.
- DTO constructor projections or Criteria constructor projections.
- Batch fetching and subselect fetching as provider extensions.
- Two-step queries: paginate IDs first, load the graph/DTO afterward.

## 22. JPQL JOIN FETCH: requesting association loading for a query

A normal query:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.id = :id
~~~

does not state that Customer is needed. With `@ManyToOne(fetch=LAZY)`, Customer may not be loaded yet.

Fetch join:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.id = :id
~~~

Java:

~~~java
PurchaseOrder order = em.createQuery(
        "SELECT o " +
        "FROM PurchaseOrder o " +
        "JOIN FETCH o.customer " +
        "WHERE o.id = :id",
        PurchaseOrder.class)
    .setParameter("id", id)
    .getSingleResult();

String customerName = order.getCustomer().getName();
~~~

When the query returns Order, the Customer association is requested to be fetched with the query even though `Order.customer` is mapped as LAZY.

### JOIN FETCH differs from regular JOIN

~~~jpql
SELECT o
FROM PurchaseOrder o JOIN o.customer c
WHERE c.name LIKE :pattern
~~~

This JOIN helps **filter** by Customer, but it does not necessarily require the provider to initialize Customer as a fetch join does.

Whereas:

~~~jpql
SELECT o
FROM PurchaseOrder o JOIN FETCH o.customer
~~~

requests **fetching** Customer.

**A filtering JOIN does not implicitly replace JOIN FETCH.**

## 23. LEFT JOIN FETCH when an association may be missing

If `Product.category` is nullable:

~~~jpql
SELECT p
FROM Product p
LEFT JOIN FETCH p.category
WHERE p.id = :id
~~~

then a Product without a Category can still appear. Conversely:

~~~jpql
SELECT p
FROM Product p
JOIN FETCH p.category
WHERE p.id = :id
~~~

uses an inner join and can exclude Products that have no Category.

### Choosing JOIN based on relationship optionality

| Situation | Typical intended meaning |
| --- | --- |
| Required relationship, non-nullable FK | `JOIN FETCH` may be appropriate |
| Nullable relationship, want to keep root | `LEFT JOIN FETCH` |
| Want to filter roots that have the association | INNER JOIN expresses that condition |
| Want all roots even without the association | LEFT JOIN |

Do not assume `LEFT JOIN FETCH` is optimal by default in every case; query plans and indexes still depend on the DBMS.

## 24. Fetch-joining a collection: one Order with many OrderLines

When you need details of one Order along with its lines:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
~~~

The SQL representation might resemble:

~~~text
Order#100 + Line#1
Order#100 + Line#2
Order#100 + Line#3
~~~

One Order is repeated across **multiple JDBC rows** because of the one-to-many relationship, and the provider must materialize one root Order with its `lines` collection.

### Why does DISTINCT often appear?

For queries returning root entities, `DISTINCT` expresses the intent to avoid duplicate roots in the result. How providers handle SQL DISTINCT and root-entity deduplication varies by provider/version. Certain Hibernate versions have their own deduplication mechanism for fetch-join results, but **you should not rely on vendor behavior as a universal JPQL rule**.

### Collection fetch joins are not free

An Order with 500 OrderLines produces 500 joined rows; the Order columns repeat in every SQL row. Data transfer and materialization costs can exceed running two queries (Order separately, Lines separately) depending on the situation.

### Do not use collection fetch joins indiscriminately in list queries

If a page has 100 Orders and each Order has 20 Lines:

~~~text
100 Orders × 20 Lines = 2,000 joined rows
~~~

With multiple collections, the row count can grow as the **product of element counts**, causing cartesian multiplication.

## 25. Fetch join and pagination is a common trap

Suppose:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines " +
        "ORDER BY o.id",
        PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

The author expects 20 Orders with all their Lines, but the collection JOIN makes the number of **SQL rows** larger than the number of root Orders. Applying LIMIT/OFFSET directly to the joined rows can truncate collections or produce wrong root pagination.

The provider may:

- Apply pagination in memory after loading many rows.
- Generate complex SQL to preserve root pagination in certain cases.
- Warn or disallow this pattern.

There is no portable rule guaranteeing the query above will always efficiently fetch 20 root entities with complete collections.

### Two-step approach

**Step 1: fetch the IDs of Orders on a page.**

~~~java
List<Long> ids = em.createQuery(
        "SELECT o.id FROM PurchaseOrder o " +
        "WHERE o.status = :status " +
        "ORDER BY o.placedAt DESC, o.id DESC",
        Long.class)
    .setParameter("status", OrderStatus.PAID)
    .setFirstResult(page * size)
    .setMaxResults(size)
    .getResultList();
~~~

**Step 2: load the Orders for that set of IDs with the appropriate fetch plan.**

~~~java
if (ids.isEmpty()) {
    return List.of();
}

List<PurchaseOrder> result = em.createQuery(
        "SELECT DISTINCT o " +
        "FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines " +
        "WHERE o.id IN :ids",
        PurchaseOrder.class)
    .setParameter("ids", ids)
    .getResultList();
~~~

The step-two SQL does not necessarily preserve the order of `ids`; re-sort according to the step-one ID order if the UI requires it.

### Note on consistency

Two separate queries may see different data states if another transaction updates data, depending on isolation/snapshot. For reports requiring a consistent snapshot, transaction boundaries and isolation levels must be specified accordingly.

## 26. Entity graph: adjusting fetching without changing the mapping

Entity graphs let you declare which associations need to be fetched for a query or a `find()` call.

For example, a use case wants PurchaseOrder together with Customer:

~~~java
import jakarta.persistence.EntityGraph;
import java.util.Map;

EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    id,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

Strengths:

- No need to change `fetch=LAZY` on the shared mapping.
- Different graphs can be defined for list/detail/edit views.
- The provider uses the graph to build an appropriate fetch plan.

**A graph does not guarantee a single SQL statement.** The provider can load the attributes via JOIN or secondary SELECTs, and may fetch additional data as permitted by semantics/spec/provider.

### Two standard hints

| Hint | Intended meaning |
| --- | --- |
| `jakarta.persistence.fetchgraph` | Attributes in the graph are treated as EAGER; unlisted attributes are treated as LAZY under graph semantics |
| `jakarta.persistence.loadgraph` | Attributes in the graph are treated as EAGER; unlisted attributes continue to follow mapping defaults |

In the older JPA 2.x namespace, hint names typically start with `javax.persistence.` instead of `jakarta.persistence.`.

### A special note

Even with a fetch graph, the provider is allowed to fetch additional state outside the graph when appropriate. Therefore, **`fetchgraph` is not a projection command saying "SELECT only these exact columns"**; if you only need an exact set of fields, use a DTO projection.

## 27. Entity graphs with subgraphs

An order detail screen needs:

~~~text
PurchaseOrder
  ├── Customer
  └── OrderLine collection
        └── Product
~~~

You can define the graph:

~~~java
import jakarta.persistence.EntityGraph;
import jakarta.persistence.Subgraph;

EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");
Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");
lineGraph.addAttributeNodes("product");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    id,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

Here:

- Customer is requested to be loaded.
- The `lines` collection is requested to be loaded.
- Each OrderLine requests Product.
- `Product.category` is not specified in the graph; it does not automatically become required screen data.

### Should every detail screen use such a deep graph?

No. If the screen does not need the whole Product entity and only needs the SKU, a DTO query across the associations may be cheaper. Deep entity graphs can create many JOINs/SELECTs and many managed entities.

### Subgraphs do not permanently alter the mapping

Another query that only loads Order ID and status can still use the LAZY mapping defaults. An entity graph only expresses loading needs for a **specific operation**.

## 28. @NamedEntityGraph: declaring reusable fetch plans

Instead of building a graph dynamically every time, you can place metadata on the entity:

~~~java
@NamedEntityGraph(
    name = "PurchaseOrder.withCustomer",
    attributeNodes = {
        @NamedAttributeNode("customer")
    }
)
@Entity
public class PurchaseOrder {
    // Mapping fields defined previously.
}
~~~

This is an annotation added to `PurchaseOrder` from section 7, **not creating a second class** in the source project.

Retrieve the graph by name:

~~~java
EntityGraph<?> graph = em.getEntityGraph(
    "PurchaseOrder.withCustomer");

List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.status = :status",
        PurchaseOrder.class)
    .setParameter("status", OrderStatus.PAID)
    .setHint("jakarta.persistence.loadgraph", graph)
    .getResultList();
~~~

### Why choose loadgraph in the example?

`loadgraph` adds the attributes in the graph to the fetch plan while preserving mapping defaults for unlisted attributes. If the entity still has default EAGER attributes, they may continue to be loaded.

With `fetchgraph`, unlisted attributes are treated as LAZY under graph semantics, though providers still have flexibility. Therefore, test it and do not treat a graph as an absolute guarantee of "removing EAGER from SQL."

### Spring Data JPA @EntityGraph

If using Spring Data JPA, repositories have the `org.springframework.data.jpa.repository.EntityGraph` annotation:

~~~java
@EntityGraph(attributePaths = {"customer"})
List<PurchaseOrder> findByStatus(OrderStatus status);
~~~

This is a **Spring Data extension**, not the `jakarta.persistence.NamedEntityGraph` annotation. For plain JPA applications, use graphs and query hints via the standard API.

## 29. DTO projection: avoid loading entities when only a few fields are needed

A list screen:

~~~text
Order ID | placedAt | status | Customer name
~~~

Does not need full managed PurchaseOrder and Customer instances if only reading.

DTO:

~~~java
package com.example.shop.dto;

import com.example.shop.OrderStatus;
import java.time.Instant;

public record OrderListRow(
        Long id,
        Instant placedAt,
        OrderStatus status,
        String customerName) {
}
~~~

JPQL:

~~~java
List<OrderListRow> rows = em.createQuery(
        "SELECT NEW com.example.shop.dto.OrderListRow(" +
        "o.id, o.placedAt, o.status, c.name) " +
        "FROM PurchaseOrder o " +
        "JOIN o.customer c " +
        "WHERE o.status = :status " +
        "ORDER BY o.placedAt DESC, o.id DESC",
        OrderListRow.class)
    .setParameter("status", OrderStatus.PAID)
    .setMaxResults(50)
    .getResultList();
~~~

### Why is this beneficial?

- Returns only the scalars needed for the screen.
- Does not depend on lazy initialization in the JSON serializer layer.
- Does not automatically load the OrderLine collection.
- Returned data is an immutable DTO, free from unintended dirty checking.
- Can paginate directly on root Order rows if the query does not JOIN a multi-valued collection.

### A DTO is not an entity

`OrderListRow` is not managed by the EntityManager. Modifying DTO fields does not automatically generate SQL UPDATEs.

### DTOs do not automatically mean fewer SQL statements in every case

A DTO query with many complex JOINs/subqueries can still be slow. However, when only a few columns are needed, it avoids loading unnecessary entity graphs and makes the read contract clearer.

## 30. An order-detail service that does not rely on lazy loading after returning

Instead of returning an entity to the controller and hoping the serializer loads the data itself:

~~~java
public PurchaseOrder getDetails(Long id) {
    return em.find(PurchaseOrder.class, id);
}
~~~

determine the detail data and return a DTO.

Example:

~~~java
package com.example.shop.dto;

import java.time.Instant;

public record OrderHeader(
        Long orderId,
        String customerName,
        Instant placedAt) {
}
~~~

~~~java
package com.example.shop.dto;

public record OrderLineSummary(
        Long lineId,
        String productSku,
        int quantity) {
}
~~~

~~~java
package com.example.shop.dto;

import java.util.List;

public record OrderDetail(
        OrderHeader header,
        List<OrderLineSummary> lines) {
}
~~~

Service:

~~~java
import com.example.shop.dto.OrderHeader;
import com.example.shop.dto.OrderLineSummary;
import com.example.shop.dto.OrderDetail;
import jakarta.persistence.EntityManager;
import java.util.List;

public OrderDetail getOrderDetail(
        EntityManager em, Long orderId) {

    OrderHeader header = em.createQuery(
            "SELECT NEW com.example.shop.dto.OrderHeader(" +
            "o.id, c.name, o.placedAt) " +
            "FROM PurchaseOrder o JOIN o.customer c " +
            "WHERE o.id = :id",
            OrderHeader.class)
        .setParameter("id", orderId)
        .getSingleResult();

    List<OrderLineSummary> lines = em.createQuery(
            "SELECT NEW com.example.shop.dto.OrderLineSummary(" +
            "l.id, p.sku, l.quantity) " +
            "FROM OrderLine l JOIN l.product p " +
            "WHERE l.order.id = :id " +
            "ORDER BY l.id ASC",
            OrderLineSummary.class)
        .setParameter("id", orderId)
        .getResultList();

    return new OrderDetail(header, List.copyOf(lines));
}
~~~

### An architectural benefit

The detail screen receives an `OrderDetail` consisting of DTOs constructed while the queries ran. No lazy entity getters need to be called after the service returns.

### Drawbacks and trade-offs

- Two queries instead of one.
- If a consistent snapshot between header and lines is required, transaction isolation must guarantee it.
- Data can change between the two SELECTs under READ COMMITTED.
- With very large numbers of lines, the service still needs appropriate pagination/streaming.

Choosing between a single JOIN FETCH query and two DTO queries depends on the use case, cardinality, and consistency needs; there is no single right choice for every case.

## 31. Why not return entities directly as JSON?

For example, a controller returns:

~~~java
return ResponseEntity.ok(orderEntity);
~~~

With lazy and bidirectional associations:

~~~text
Order -> Customer -> orders -> Customer -> ...
Order -> lines -> Order -> ...
~~~

The serializer may:

- Call `getCustomer()` and `getLines()` outside a transaction.
- Trigger a lazy initialization error when the context has closed.
- Trigger a burst of unexpected SELECTs if the context is still open.
- Traverse bidirectional relationships causing recursion/stack overflow.
- Accidentally expose fields that should not be public.

### The right approach

Design an API DTO:

~~~text
Persistence entity -> service fetch/projection -> API DTO -> JSON
~~~

The DTO contains only the fields defined in the return contract; no proxies or lazy collections are dragged along.

### @JsonIgnore does not change the fetch plan

Serializer annotations like `@JsonIgnore` can prevent reading a field during serialization, but they **do not change EAGER mappings**, do not automatically optimize JOINs, and do not solve N+1 queries inside the service. This is a JSON presentation tool, not a JPA loading tool.

## 32. Open Session in View (OSIV): why it is not a universal solution

Some web applications keep the persistence context/session open until the end of response rendering. This can allow the serializer to access lazy associations after the service has returned.

~~~text
HTTP request
   |
   v
Service ends transaction
   |
   v
JSON serialization accesses LAZY
   |
   +-- May issue SELECTs while rendering response
   |
   v
Close EntityManager at end of request
~~~

OSIV can make lazy initialization errors disappear in some situations, but it has drawbacks:

- SQL executes in the view/serializer layer, making it hard to observe and control.
- N+1 can occur outside the time the service ran its queries.
- Queries issued after the main transaction may read a different snapshot.
- Unit-of-work boundaries and layer responsibilities blur.
- Increases persistence context/connection hold time depending on configuration.

**Do not treat OSIV as an excuse to skip fetch plan design.** For clean APIs and business logic, DTOs/projections inside the transaction boundary are usually easier to control.

## 33. EAGER on collections: why caution is required

Example:

~~~java
@OneToMany(
    mappedBy = "order",
    fetch = FetchType.EAGER
)
private List<OrderLine> lines;
~~~

With a single Order and just a few OrderLines, EAGER can look simple. But for a list page of hundreds of Orders, the consequences can be:

- Loading all lines that the UI does not use.
- Extra SQL SELECTs per Order.
- JOINs multiplying row counts by collection sizes.
- Increased hydration time, memory usage, and GC pressure.
- Complexity when fetching multiple collections simultaneously.
- Difficulty "turning off" fetching in a specific query because an EAGER mapping is a load requirement.

### Multiple EAGER collections

Suppose an Order has:

~~~text
10 lines
8 adjustments
5 notes
~~~

Fetch-joining all three can produce:

~~~text
10 × 8 × 5 = 400 JDBC rows
~~~

for a single Order if the SQL forms a product of the collections. These numbers illustrate cardinality rather than claiming every provider always JOINs all three collections; however, the cartesian product risk is real.

### Hibernate MultipleBagFetchException

Hibernate has a restriction when concurrently fetching multiple bag-valued collections in certain configurations/queries and may throw `MultipleBagFetchException`. This is a **Hibernate-specific exception**, not a portable JPA term. Do not blindly change `List` to `Set` just to dodge the exception if the domain semantics of the collection are not a set.

### How to handle it

Usually keep to-many associations LAZY by default, then load purposefully:

- One association via JOIN FETCH when counts are reasonable.
- A second query for large associations.
- Selective entity graphs.
- Provider batch/subselect fetching.
- DTO projections for read-only screens.

## 34. Batch fetching: reducing N+1 without changing LAZY to EAGER

Suppose 100 managed Orders are held and Customer names are needed. Instead of SELECTing each Customer one by one, a provider can load multiple Customer IDs in a batch:

~~~text
SELECT orders ...

SELECT customers WHERE id IN (1,2,...,32)
SELECT customers WHERE id IN (33,...,64)
SELECT customers WHERE id IN (65,...,96)
SELECT customers WHERE id IN (97,...)
~~~

This is the **batch fetching** strategy, distinct from changing the mapping to EAGER.

### Hibernate-specific: @BatchSize

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@org.hibernate.annotations.BatchSize(size = 32)
private Customer customer;
~~~

Or some Hibernate configurations have the `hibernate.default_batch_fetch_size` property. These mechanisms are **not part of the standard JPA API**, and support/syntax may vary across Hibernate versions.

### When is batch fetching useful?

- Many lazy associations of the same kind are accessed within one persistence context.
- JOIN FETCH would create too many rows due to collection fan-out.
- You want to keep mappings LAZY while optimizing bulk access patterns.

### Do not assume batch fetching is always fastest

A batch size that is too large can produce massive IN-lists, exceeding DBMS bind limits or yielding poor SQL plans. A batch size that is too small still issues many round-trips. Measure performance on representative data.

## 35. Subselect fetching and provider-specific strategies

Some providers, notably Hibernate, can fetch collections using a subselect based on the set of owner entities just queried.

Diagram:

~~~text
SELECT Orders WHERE status='PAID'
   |
   v
N managed Orders
   |
   v
When lines are needed:
SELECT Lines WHERE order_id IN
  (result/subquery related to loaded Orders)
~~~

Hibernate has configurations like `@Fetch(FetchMode.SUBSELECT)`, though this is a proprietary extension. Do not write `@Fetch` and claim all JPA providers support it.

### Comparing strategies

| Strategy | Characteristics | Common risks |
| --- | --- | --- |
| JOIN fetch | Loads together in one query along the association | Row multiplication, collection pagination |
| Secondary SELECT | Loads separately when needed | N+1 if called repeatedly |
| Batch fetch | Groups multiple IDs into a query | Batch size and IN-list limits |
| Subselect fetch | Loads collections for a set of owners via subquery | Large query, provider-dependent |
| DTO projection | Loads only the fields needed for reading | No managed entities/lifecycle |

Each approach solves a different problem. **`FetchType.LAZY` does not pick a fixed strategy** from this table.

## 36. @EntityGraph is not a SELECT projection

A common misconception is thinking:

~~~java
graph.addAttributeNodes("customer");
~~~

means the SQL will return only the exact columns of PurchaseOrder and Customer. However, if the query returns a **PurchaseOrder entity**, JPA still needs the persistent state required to materialize the entity, and the provider may load additional attributes depending on mapping/implementation.

### Entity graph

Returns entities:

~~~java
PurchaseOrder managedOrder = em.find(
    PurchaseOrder.class, id,
    Map.of("jakarta.persistence.fetchgraph", graph));
~~~

### DTO projection

Returns scalars into a DTO:

~~~jpql
SELECT NEW com.example.shop.dto.OrderListRow(
    o.id, o.placedAt, o.status, c.name
)
FROM PurchaseOrder o JOIN o.customer c
~~~

| Question | Entity graph | DTO projection |
| --- | --- | --- |
| Want managed entities? | Yes | No |
| Need to load associations per use case? | Yes | Only fields expressed in the query |
| Dirty checking on entities? | Yes, while entity is managed | No |
| Control projected columns? | Not the primary goal | Yes |
| Suitable for read-only list APIs? | Possibly | Usually very suitable |
| Suitable for further operations on entities? | Suitable | Need to load entities separately |

Do not choose an entity graph if the real goal is reducing the SELECT to a few scalars and you definitely do not need managed entities.

## 37. Queries returning already-managed entities and freshness

Within the same persistence context:

~~~java
PurchaseOrder first = em.find(
    PurchaseOrder.class, id);

PurchaseOrder again = em.createQuery(
        "SELECT o FROM PurchaseOrder o WHERE o.id=:id",
        PurchaseOrder.class)
    .setParameter("id", id)
    .getSingleResult();

System.out.println(first == again); // true
~~~

The EntityManager must maintain **one managed instance per entity identity** within the context.

However, this does not mean:

- The second query automatically refreshes all fields from the DB.
- All LAZY associations are automatically initialized.
- An EAGER mapping lets a transaction see uncommitted writes of another transaction.

### Fetch timing differs from freshness

`LAZY/EAGER` describes **when association data needs to be loaded**. **Freshness** depends on the context cache, transaction snapshot/isolation, explicit `refresh()`, and external caching mechanisms.

For example, a Customer already managed with an old name can be reused in a new query even if another transaction's SQL updated the name. Do not try to solve stale data merely by changing LAZY to EAGER.

## 38. Fetch type, transaction, and isolation are three independent axes

Suppose:

~~~text
Transaction A:
  LOAD Order
  Customer LAZY not yet loaded

Transaction B:
  UPDATE Customer.name
  COMMIT

Transaction A:
  order.getCustomer().getName()
~~~

Which value of the name is read?

That depends on:

- Whether Transaction A uses READ COMMITTED or snapshot/repeatable-read.
- Whether Customer is already in A's persistence context/cache.
- Which database is used and how its MVCC/locking works.
- Whether the provider lazy-loads via a separate query at access time.

**LAZY does not guarantee fresher data than EAGER**, just as EAGER does not guarantee a more consistent snapshot than LAZY.

### Flush mode is not fetch mode

`FlushModeType.AUTO` or `COMMIT` relates to **synchronizing JPA changes to the database** before queries/commits. `FetchType.EAGER/LAZY` relates to **reading/loading associations and attributes**.

Do not confuse them:

~~~text
Fetch = what data is read and when.
Flush = when pending context changes are synchronized to the DB.
Commit = confirming the transaction.
Isolation = what another transaction can see.
~~~

## 39. EAGER/LAZY and cascade are completely different

A mapping:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    fetch = FetchType.LAZY,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

declares three groups of behavior:

| Option | Purpose |
| --- | --- |
| `cascade = ALL` | Propagates defined lifecycle operations |
| `fetch = LAZY` | Hints to load the collection on demand |
| `orphanRemoval = true` | Removes child entities according to association orphan semantics |

**There is no direct implication between them:**

- Cascade ALL **does not mean** EAGER fetch.
- LAZY **does not prevent** cascade remove when the application deletes the root, per JPA rules.
- Orphan removal **does not mean** the collection must be EAGER in every SELECT.

The provider may have to load/execute extra SQL during cascade/remove, but that is the cost of performing the lifecycle operation, not a reason to change mapping fetch globally.

## 40. EAGER/LAZY and optional/nullable are not the same

Two mappings:

~~~java
@ManyToOne(
    fetch = FetchType.LAZY,
    optional = false
)
@JoinColumn(nullable = false)
private Customer customer;
~~~

and:

~~~java
@ManyToOne(
    fetch = FetchType.LAZY,
    optional = true
)
@JoinColumn(nullable = true)
private Customer customer;
~~~

differ in **association optionality**, not fetch policy. Both request LAZY.

### Nullable associations can return null

With:

~~~java
Customer customer = order.getCustomer();
~~~

If the FK is actually NULL and the mapping is optional, Java can return `null` without an entity instance. If the FK is non-NULL, the provider can return a proxy/reference and only load the full Customer when access requires it.

### The inverse @OneToOne case

When the FK resides in the other table, the provider may need SQL to know "whether the association exists"; thus, `optional = true` combined with `fetch = LAZY` on an inverse one-to-one can be hard to optimize without enhancement.

Do not interpret `optional=false` as "must be EAGER" or `optional=true` as "must be LAZY."

## 41. N+1 can be triggered by toString, equals, and logging

An innocent-looking line:

~~~java
logger.info("Order = {}", order);
~~~

if `PurchaseOrder.toString()` accesses:

~~~java
customer.getName()
lines.size()
~~~

then logging can trigger SELECTs or lazy initialization errors when the context has closed.

Similarly:

- Lombok `@Data` or auto-generated `toString` can pull in entire associations.
- `equals()/hashCode()` iterating collections or associations can issue SQL, cause recursion, or produce unpredictable behavior.
- Debugger/IDE inspection sometimes displays properties by invoking getters and accidentally initializes lazy state.

### A safer toString

~~~java
@Override
public String toString() {
    return "PurchaseOrder{id=" + id +
           ", status=" + status + "}";
}
~~~

Do not include Customer, lines, Product, or Category in a default `toString` just for debugging convenience.

### equals/hashCode needs an entity identity strategy

The `equals/hashCode` strategy depends on generated primary keys, business keys, proxies, and lifecycle. Whichever strategy you choose, **do not use the entire lazy object graph** as default comparison data.

## 42. Using PersistenceUnitUtil.isLoaded()

JPA provides an API to check loaded state:

~~~java
import jakarta.persistence.PersistenceUnitUtil;

PersistenceUnitUtil util =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil();

PurchaseOrder order =
    em.find(PurchaseOrder.class, id);

boolean linesLoaded =
    util.isLoaded(order, "lines");

boolean entityLoaded =
    util.isLoaded(order);
~~~

`PersistenceUnitUtil.isLoaded(entity, attributeName)` reports the load state according to the JPA provider's contract. This is a more portable approach when you do not want to depend directly on Hibernate-specific APIs.

### Do not use it as a promise that LAZY is always false initially

Even with a LAZY mapping:

~~~java
@OneToMany(fetch = FetchType.LAZY)
private List<OrderLine> lines;
~~~

the provider may already have loaded `lines` due to a fetch join, graph, cache, or specific strategy. Therefore, tests should not assume every LAZY association is always `isLoaded == false` right after `find()` across all providers.

### Hibernate-specific API

Hibernate also has APIs such as:

~~~java
org.hibernate.Hibernate.isInitialized(order.getLines());
~~~

This is a Hibernate extension, not a standard JPA API. If the project aims for portability, prefer the JPA API and SQL observation.

## 43. Diagnosing N+1 via actual SQL

A workflow:

1. Enable SQL logging in an appropriate dev/test environment.
2. Prepare a fixture with sufficiently many Orders, Customers, and lines.
3. Invoke the actual use case rather than just calling the repository method without traversing results.
4. Count the SELECTs and round-trips.
5. Observe JOINs, IN-lists, query plans, and amount of data.
6. Re-run with JOIN FETCH, entity graph, or DTO.
7. Compare execution time, memory, and rows returned.

### Why must you run the actual use case?

With a LAZY collection, `getResultList()` may issue only one SELECT, while subsequent serialization issues N SELECTs. A benchmark that stops right after the query will **fail to measure the true cost** of the screen.

### Measuring with provider statistics

Hibernate provides statistics such as `SessionFactory.getStatistics()` in respective versions/configurations, which can count prepared statements and entity/collection fetches. This is a provider-specific API; using it in tests requires enabling statistics and proper reset/isolated measurement.

### Do not run sensitive SQL logging recklessly in production

Bind parameters can contain customer data, tokens, or business identifiers. Log only in appropriate environments or mask data according to security policies.

## 44. Testing fetch plans against a real database

An integration test can verify the characteristics requested by a use case:

~~~java
EntityManager em = emf.createEntityManager();
try {
    PurchaseOrder order = em.createQuery(
            "SELECT o FROM PurchaseOrder o " +
            "JOIN FETCH o.customer " +
            "WHERE o.id = :id",
            PurchaseOrder.class)
        .setParameter("id", orderId)
        .getSingleResult();

    PersistenceUnitUtil util =
        emf.getPersistenceUnitUtil();

    if (!util.isLoaded(order, "customer")) {
        throw new AssertionError(
            "Customer must be fetched");
    }
} finally {
    em.close();
}
~~~

This illustrates checking the **requested fetch outcome**, not a complete JUnit test. An actual test also needs transactions/fixtures suited to the DBMS, provider, and persistence unit policy.

### What should be verified

- List queries do not inadvertently pull thousands of lines.
- Detail queries return all required data before closing the context.
- SQL result size and SELECT counts do not exceed acceptable regression thresholds.
- No N+1 occurs when serializing DTOs or rendering views.
- Root Order pagination returns the exact number of elements, not truncated by collection JOINs.
- Nullable associations are handled properly.
- No reliance on OSIV to read data after the service.

### What should not be asserted absolutely

Do not write a portable test claiming "a LAZY mapping must issue strictly 0 secondary SELECTs when loading the root," because LAZY is a hint. To enforce specific SQL counts, tests must be tied to a **specific provider/configuration** and treated as performance/SQL-plan tests rather than general JPA specification requirements.

## 45. Common mistakes when distinguishing EAGER and LAZY

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Loading Order loads Customer immediately | `@ManyToOne` defaults to EAGER | Declare LAZY if appropriate, measure provider |
| Loading User loads Profile immediately | `@OneToOne` defaults to EAGER | Check LAZY/enhancement/inverse to-one |
| Fetching 100 Orders issues many SELECTs | EAGER secondary selects or LAZY traversal | Query fetch plan/DTO/batch |
| LAZY yet getter triggers SELECT | Accessing unloaded attribute | Fetch intentionally within boundary |
| LazyInitializationException | Hibernate context closed before access | Load data/DTO before returning |
| Changing collection to EAGER slows queries | To-many graph too large | Keep LAZY, fetch per use case |
| JOIN FETCH drops a Product without Category | Using INNER JOIN for nullable association | Use LEFT JOIN FETCH |
| Has `JOIN c.customer` yet still SELECTs Customer | Filtering JOIN is not necessarily a fetch join | Use JOIN FETCH/graph/DTO |
| Graph includes Customer yet SQL still runs multiple statements | Graph does not guarantee one SQL | Measure provider SQL strategy |
| fetchgraph still loads extra data | Provider may fetch more per spec | Use DTO if exact projection is needed |
| `@Basic(fetch=LAZY)` still fetches LOB column | Provider lacks support/enhancement | DTO/split entity or enhancement |
| To-one LAZY still queries early | Proxy/enhancement/inverse one-to-one | Check FK, optional, provider behavior |
| `getLines().size()` loads hundreds of rows | Collection lazy wrapper is not extra-lazy | Separate COUNT query if only count is needed |
| Paginated query + JOIN FETCH lines returns wrong page | Collection JOIN multiplies rows | Page root IDs first, fetch afterward |
| Fetching two collections together multiplies rows | Cartesian product/multiple bag | Split queries/graphs or batch |
| Managed object still reads stale field | Identity map does not auto-refresh | Refresh/isolation/new context |
| Modifying entity after clear does not write to DB | Entity detached after clear | Load new managed entity |
| JSON serializer issues SELECT outside service | Serializer traverses associations | Use API DTOs, close boundary clearly |
| Entity `toString` triggers unexpected queries | `toString` touches LAZY fields | Log only ID/basic fields |
| `CascadeType.ALL` assumed to mean EAGER | Confusing lifecycle with fetch | Separate the two concepts |
| `@JsonIgnore` expected to reduce EAGER SQL | Serializer annotation does not alter fetch | Design JPA fetch plan |
| OSIV hides N+1 issues | Queries run in the view layer | DTO/query fetch inside service |
| Asserting `isLoaded` is always false when LAZY | LAZY is only a hint; graph/cache may load | Test by contract, measure SQL |
| Sort/filter attributes cause redundant JOINs | Criteria builder creates association joins | JOIN only when needed, inspect SQL |
| Fetching too much for COUNT reports | Loading entities instead of aggregates | Query scalar COUNT/SUM |

## 46. A method for choosing mappings in a new project

When designing a new entity, you can follow these steps:

1. **Determine cardinality:** to-one or to-many; nullable or required.
2. **Know the JPA defaults:** to-one EAGER, to-many LAZY, Basic EAGER.
3. **Evaluate use cases:** how many screens use the association? Does each use need the entire object?
4. **Consider declaring LAZY on to-one:** often suitable for association-rich domains, but must be verified on the provider.
5. **Keep collections LAZY by default**, unless there is a clear reason and small cardinality.
6. **Separate fetch plans by query:** list, detail, report, and export have different needs.
7. **Use DTOs for read-only endpoints** when only a few fields are required.
8. **Control transaction boundaries:** build DTOs while data is accessible; do not pass lazy entities to the serializer.
9. **Measure N+1 and row multiplication:** query counts are only one metric; also check data volume and latency.
10. **Watch pagination and multiple collections:** do not fetch-join large sets and blindly apply limit.
11. **Separate cascade/orphanRemoval from fetch:** review each annotation by its responsibility.
12. **Write integration tests on the real provider:** especially for lazy basic fields and inverse one-to-one.

### Should every association be set to LAZY?

This can be a **good starting point** in many domains, but it is not a hard rule:

- LAZY to-one is not always perfectly deferred.
- Some small, required entities that are always used together may fit EAGER.
- An EAGER mapping can be costly when the entity is queried from many use cases.
- You can use graphs/fetch joins to opt into EAGER per query rather than setting it globally by default.

**Decisions should be based on workload and implementation capabilities, not just a slogan.**

## 47. Practice exercises

### Exercise 1 — Default of @ManyToOne

With:

~~~java
@ManyToOne
private Customer customer;
~~~

Does JPA default to EAGER or LAZY?

**Hint:** EAGER. If you want a deferred-loading hint, declare `fetch = FetchType.LAZY`.

### Exercise 2 — Default of @OneToMany

With:

~~~java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
~~~

What is the default?

**Hint:** LAZY.

### Exercise 3 — EAGER and JOIN

Does `@ManyToOne(fetch=EAGER)` require using an SQL JOIN?

**Hint:** No. The provider can use a secondary SELECT or another strategy to satisfy eager fetching.

### Exercise 4 — LAZY is a hint

If `@Basic(fetch=LAZY)` is declared on a String LOB, can we claim every provider avoids loading this column on the initial SELECT?

**Hint:** No; appropriate support/enhancement is required—measure the SQL.

### Exercise 5 — N+1 with LAZY

A page has 100 Orders, and code loops calling `order.getCustomer().getName()`. Why can it still issue many queries despite LAZY being declared?

**Hint:** Each unloaded Customer may require a separate SELECT. Design a JOIN FETCH, entity graph, or DTO.

### Exercise 6 — N+1 with EAGER

If `customer` is changed to EAGER, is N+1 guaranteed to disappear?

**Hint:** No. The provider can still load Customers using secondary SELECTs.

### Exercise 7 — Error after EntityManager closes

A service returns a detached PurchaseOrder entity; the controller calls `getLines().size()` and hits a Hibernate `LazyInitializationException`. Why?

**Hint:** The collection is uninitialized, and there is no longer a session/persistence context to load more data.

### Exercise 8 — JOIN vs. JOIN FETCH

Two JPQL queries:

~~~jpql
SELECT o FROM PurchaseOrder o JOIN o.customer c
~~~

~~~jpql
SELECT o FROM PurchaseOrder o JOIN FETCH o.customer
~~~

How do they differ in purpose?

**Hint:** A regular JOIN uses the relationship for conditions/traversal; JOIN FETCH requests loading the association.

### Exercise 9 — INNER vs. LEFT

`Product.category` is nullable. Which Products can a `JOIN FETCH p.category` query drop?

**Hint:** Products without a Category. Use `LEFT JOIN FETCH` if you want to keep them.

### Exercise 10 — Pagination with collections

Why can `setMaxResults(20)` on a `LEFT JOIN FETCH o.lines` query be risky?

**Hint:** One Order produces multiple JDBC rows; row-level limits may not correspond to 20 root Orders.

### Exercise 11 — Entity graph

The `Order.customer` mapping is LAZY, yet one use case wants to load Customer immediately. Which tools can be used without changing the global mapping?

**Hint:** `JOIN FETCH` or an entity graph containing the `customer` attribute.

### Exercise 12 — fetchgraph and loadgraph

What is the difference between `jakarta.persistence.fetchgraph` and `jakarta.persistence.loadgraph`?

**Hint:** Both request loading the attributes in the graph; `fetchgraph` treats unspecified attributes as LAZY under graph semantics, while `loadgraph` keeps mapping defaults for remaining attributes, within the provider's allowance to fetch more.

### Exercise 13 — DTO

A list API only needs Order ID, status, and Customer name. Does it need to return managed Order + managed Customer?

**Hint:** Not required. Use a JPQL constructor projection returning a DTO.

### Exercise 14 — @ElementCollection

A set of String keywords is mapped with `@ElementCollection`. What is the default fetch?

**Hint:** LAZY.

### Exercise 15 — Cascade

Does `cascade=CascadeType.ALL` make `lines` EAGER?

**Hint:** No. Cascade manages lifecycle operations; `FetchType` manages fetch timing.

### Exercise 16 — Inverse one-to-one

Why might `@OneToOne(mappedBy="user",fetch=LAZY)` still require SQL when reading User?

**Hint:** The provider may have to determine whether a UserProfile exists, especially when nullable and without enhancement.

### Exercise 17 — isLoaded

Can `PersistenceUnitUtil.isLoaded(order,"lines")` be used to check loaded status? If `lines` is declared LAZY, must the result initially be false?

**Hint:** Yes, the API checks status; no, it is not required to be false because LAZY is only a hint and a query may have already fetched it.

### Exercise 18 — toString

Why can an auto-generated `toString` containing Customer and lines cause the application to issue SQL during logging?

**Hint:** `toString` accesses lazy associations.

### Exercise 19 — Collection fetch graph

A graph loads Order + lines + Product for detail display. Should that same graph be used for an API paginating 50,000 Orders?

**Hint:** Not by default; deep graphs produce many rows/entities and can break pagination efficiency.

### Exercise 20 — Batch fetching

While keeping `@ManyToOne(fetch=LAZY)`, can SELECTs be reduced by loading multiple Customers by ID in a single query?

**Hint:** Yes, via batch fetching or an appropriate query-level fetch design; `@BatchSize` is Hibernate-specific.

### Exercise 21 — Transaction isolation

A LAZY association is accessed only after another transaction commits. Is it guaranteed to always see the latest value?

**Hint:** No; it also depends on snapshots, isolation, first-level/second-level caches, and fetch timing.

### Exercise 22 — Understanding the first-level cache

A Customer is already managed in the EntityManager. If two Orders reference the same Customer, does JPA need to create two independent managed Customer instances?

**Hint:** No; the identity map keeps the same entity identity within the context.

### Exercise 23 — Counting a collection

To display the number of OrderLines for each Order, should you load `order.getLines()` for 1,000 Orders and call `size()`?

**Hint:** Usually no. Use JPQL `COUNT`/`GROUP BY` or a projection suited to the requirement.

### Exercise 24 — Serializer errors

An API returns an entity directly, and the serializer traverses bidirectional relationships causing recursion. How can this be solved sustainably?

**Hint:** Use DTOs defining a clear API schema; serializer annotations are only localized measures and do not replace a fetch plan.

## 48. Quick reference table

| Situation | Key takeaway |
| --- | --- |
| `@ManyToOne` without `fetch` | Default **EAGER** |
| `@OneToOne` without `fetch` | Default **EAGER** |
| `@OneToMany` without `fetch` | Default **LAZY** |
| `@ManyToMany` without `fetch` | Default **LAZY** |
| `@ElementCollection` without `fetch` | Default **LAZY** |
| `@Basic` without `fetch` | Default **EAGER** |
| Does EAGER guarantee a single JOIN? | **No** |
| Does LAZY guarantee no SQL before getter? | **No**, it is a hint |
| Does EAGER automatically prevent N+1? | **No** |
| Does LAZY automatically prevent N+1? | **No** |
| Lazy collection after detach | May not be able to initialize |
| Hibernate `LazyInitializationException` | Hibernate-specific exception |
| Want to load Customer in a query | `JOIN FETCH o.customer` or graph |
| Only want to filter by Customer | `JOIN o.customer c`, does not default to fetching |
| Want to keep root when association is nullable | `LEFT JOIN FETCH` when appropriate |
| Paginating roots with to-many fetch join | Avoid directly; page IDs then fetch |
| Only need a few columns for API | Prefer DTO projection |
| Want to check if attribute is loaded | `PersistenceUnitUtil.isLoaded(entity, attr)` |
| LAZY basic LOB | May require bytecode enhancement |
| Inverse lazy `@OneToOne` | Check provider/optional/bytecode |
| `@JsonIgnore` | Does not change JPA fetch plan |
| `CascadeType.ALL` | Does not mean EAGER |
| Query-level fetch graph | Adjusts per use case without altering global mapping |
| FetchType and transaction isolation | Independent concepts |
| N+1 | Measure SQL/round-trips across the **entire use case** |

## Conclusion

**Eager (`EAGER`) and lazy (`LAZY`) loading at the JPA mapping level** are two policies regarding when attributes or associations are loaded, **not two fixed SQL strategies**. `EAGER` is a requirement to load data under the JPA contract, which may be fulfilled using JOINs, secondary SELECTs, or caching; `LAZY` is a hint to defer loading and is not always implemented identically by providers, especially for basic fields and certain one-to-one associations.

Remember the defaults: **`@ManyToOne` and `@OneToOne` are EAGER; `@OneToMany`, `@ManyToMany`, and `@ElementCollection` are LAZY; `@Basic` is EAGER**. Using LAZY appropriately helps avoid loading unnecessary graphs, but it does not automatically eliminate N+1. When a use case needs an association, choose a dedicated fetch plan via `JOIN FETCH`, entity graphs, batch fetching, or DTO projections, while accounting for JOIN cardinality, pagination, and persistence context boundaries.

A solid design separates **mapping defaults**, **per-query fetch plans**, **transaction/persistence context lifecycle**, and **database visibility**. By loading only what the business logic needs, controlling serialization, and measuring actual SQL, a JPA application avoids unexpected lazy-loading errors while reducing I/O, memory, and latency costs.
