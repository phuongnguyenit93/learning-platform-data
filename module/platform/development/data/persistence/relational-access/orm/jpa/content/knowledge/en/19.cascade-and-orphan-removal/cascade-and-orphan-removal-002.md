# Applying `CascadeType.PERSIST` to Graphs with New Entities

## 1. The problem: saving an entire object graph in a single operation

In Jakarta Persistence (JPA), business data is rarely created as isolated objects. When receiving an order, an application may simultaneously create an **order**, **order lines**, and **order line adjustments**, then link them to an existing **customer** and **products** in the database.

Example:

```text
                         New PurchaseOrder
                                |
                    +-----------+-----------+
                    |                       |
                    v                       v
               New OrderLine            New OrderLine
                    |                       |
                    v                       v
               Product #7                Product #9
               (existing)                (existing)

PurchaseOrder ---------> Customer #12 (existing)
```

We want to only call:

```java
em.persist(order);
```

so that **the new Order and OrderLines are saved**, while **the existing Customer and Products are referenced rather than duplicated**.

This is a classic use case for **`CascadeType.PERSIST`**: when calling `persist` on an entity, JPA can **propagate the persist operation along associations declared with cascade PERSIST**, across levels of the object graph.

However, cascade **does not automatically apply to every referenced object**. It also differs from setting a foreign key, differs from `orphanRemoval`, and should not be used indiscriminately on entities with independent lifecycles. This lesson explains how to design the graph, choose the right cascade direction, create new data, and verify database outcomes.

## 2. Concepts to distinguish

### 2.1. New, managed, and detached entities

An object annotated with `@Entity` is not necessarily saved yet:

```java
OrderLine line = new OrderLine("KEYBOARD", 2);

System.out.println(em.contains(line)); // false: new/transient.
```

After calling `persist` on a valid new entity:

```java
em.persist(line);
System.out.println(em.contains(line)); // true: managed.
```

Key states:

| State | Meaning | Scenario |
|---|---|---|
| **New/transient** | Java object not yet managed by a persistence context; not yet entered into JPA persistence | `new OrderLine(...)` |
| **Managed** | Instance currently tracked by a persistence context | `em.persist(newLine)` or `em.find(...)` |
| **Detached** | Instance once managed but no longer in the current context | Object from an old request/context, after `detach`, `clear`, or `close` |
| **Removed** | Entity marked for removal in the context | `em.remove(managedLine)` |

`CascadeType.PERSIST` is meant to **propagate bringing new entities under management**. It is not a mechanism to arbitrarily synchronize a detached entity, nor is it a check for whether an object already exists in the database.

### 2.2. What is an object graph?

An *object graph* consists of entities as nodes and references/collections as edges:

```text
Order
  |
  +---- customer ------> Customer
  |
  +---- lines ---------> Line A
  |                       |
  |                       +---- product ---> Product
  |
  +---- lines ---------> Line B
                          |
                          +---- product ---> Product
```

Edges can be mapped with `@OneToOne`, `@OneToMany`, `@ManyToOne`, or `@ManyToMany`.

JPA **does not simply traverse every edge of a Java graph to automatically INSERT all nodes**. Propagation depends on the cascade configuration **on the specific association and operation being performed**.

### 2.3. What is cascade PERSIST?

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

When `em.persist(order)` is called, the `PERSIST` operation can propagate to each `OrderLine` in `order.lines`. If the lines are **new**, they enter the persistence workflow alongside Order.

If multiple cascade types are needed:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    }
)
private List<OrderLine> lines = new ArrayList<>();
```

`CascadeType.ALL` includes `REMOVE`, `REFRESH`, `DETACH`, and `MERGE`, not just `PERSIST`. Therefore, **you do not need to add `ALL` solely to save new children**.

## 3. Two independent responsibilities: saving entities and writing links

A common mistake is thinking "having cascade automatically makes foreign keys right." In practice, **two separate concerns** must be addressed:

1. **Lifecycle:** is the new child entity persisted?
2. **Relationship:** is the association owning side set properly so JPA writes the foreign key/join table?

With a bidirectional Order–OrderLine relationship:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLine> lines = new ArrayList<>();
```

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
```

`OrderLine.order` is the **owning side** because it contains `@JoinColumn` pointing to `order_lines.order_id`. `PurchaseOrder.lines` is the inverse side because it has `mappedBy = "order"`.

If you only call:

```java
order.getLines().add(line);
```

then OrderLine may be persisted via cascade, **but the `line.order` field may remain null**. On flush, the `order_id NOT NULL` column can violate its constraint.

The right approach is using a helper to synchronize both sides:

```java
public void addLine(OrderLine line) {
    if (line == null) {
        throw new IllegalArgumentException("Line cannot be null");
    }

    lines.add(line);
    line.setOrder(this); // Owning side is set.
}
```

**Cascade controls persist propagation; the owning side controls the association written to the database.** Both are needed to persist a multi-entity graph with valid foreign keys.

## 4. Complete example: new Order, new Lines, existing Customer and Products

To clearly see cascade boundaries, we define these entities:

- `Customer`: already exists, referenced by many Orders.
- `Product`: already exists, referenced by many OrderLines.
- `PurchaseOrder`: newly created source entity.
- `OrderLine`: new entities whose lifecycle depends on PurchaseOrder.

Each OrderLine stores the locked-in quantity and unit price; these values **are not placed on Product** because the same Product can appear with different quantities/prices across multiple orders.

### 4.1. Illustrative schema

PostgreSQL example:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(40) NOT NULL UNIQUE,
    CONSTRAINT fk_purchase_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT fk_lines_product
        FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE INDEX ix_lines_order_id ON order_lines(order_id);
CREATE INDEX ix_lines_product_id ON order_lines(product_id);
```

One Order has many Lines; one Product can be referenced by many Lines. The database ensures foreign keys point to valid records.

### 4.2. Customer and Product are shared entities

**`Customer.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected Customer() {
    }

    public Customer(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }
}
```

**`Product.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 80)
    private String sku;

    @Column(name = "name", nullable = false, length = 160)
    private String name;

    protected Product() {
    }

    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }
}
```

In the Create Order use case, **there is no reason to re-persist existing Customers/Products**. The service loads those entities from the current `EntityManager` or uses managed references according to an appropriate existence-checking policy.

### 4.3. PurchaseOrder owns the lifecycle of OrderLines

**`PurchaseOrder.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.*;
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

    @Column(name = "order_code", nullable = false,
            unique = true, length = 40)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode, Customer customer) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("Invalid order code");
        }
        this.orderCode = orderCode;
        this.customer = Objects.requireNonNull(customer);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line, "line");
        lines.add(line);
        line.setOrder(this);
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

Key decisions:

- `PurchaseOrder.lines` has **`cascade=PERSIST`** because lines are created together with the order.
- `PurchaseOrder.customer` **does not have cascade PERSIST** because Customer has an independent lifecycle.
- `mappedBy="order"` points to the Java property in `OrderLine`.
- The `addLine` helper enforces setting the owning side `OrderLine.order`.

We intentionally **omit `orphanRemoval` for now** to focus on graph creation. When designing line-deletion operations later, decide separately whether a line should be deleted upon leaving an Order.

### 4.4. OrderLine contains two ManyToOne relationships

**`OrderLine.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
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

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {
    }

    public OrderLine(
            Product product, int quantity, BigDecimal unitPrice) {
        this.product = Objects.requireNonNull(product);

        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }

        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    void setOrder(PurchaseOrder order) {
        this.order = order;
    }

    public Long getId() {
        return id;
    }

    public Product getProduct() {
        return product;
    }

    public PurchaseOrder getOrder() {
        return order;
    }
}
```

In `OrderLine`:

- `order` is a foreign key to the new Order, which will become managed in the same graph.
- `product` is a foreign key to an existing Product, **not cascading persist to Product**.
- `quantity` and `unitPrice` are attributes of the line item itself.
- `setOrder` is package-private so Order's helper establishes the relationship; production code may apply different encapsulation.

### 4.5. Building the graph and persisting Order once

Assume Customer #12 along with Products #7 and #9 already exist in the database:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    Customer customer = em.find(Customer.class, 12L);
    Product keyboard = em.find(Product.class, 7L);
    Product mouse = em.find(Product.class, 9L);

    if (customer == null || keyboard == null || mouse == null) {
        throw new IllegalArgumentException(
            "Customer or Product does not exist");
    }

    PurchaseOrder order =
        new PurchaseOrder("PO-2026-001", customer);

    OrderLine first = new OrderLine(
        keyboard, 2, new BigDecimal("890000.00"));

    OrderLine second = new OrderLine(
        mouse, 1, new BigDecimal("240000.00"));

    order.addLine(first);
    order.addLine(second);

    // Only persist the new root; PERSIST cascades to lines.
    em.persist(order);

    em.flush(); // Not required for every use case,
                // but helps surface DB errors before commit.

    System.out.println(em.contains(order));  // true.
    System.out.println(em.contains(first));  // true.
    System.out.println(em.contains(second)); // true.

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

The snippet uses `jakarta.persistence.EntityTransaction`, `java.math.BigDecimal`, and an open `EntityManager em`. In Spring/Jakarta EE, transactions are usually managed by the framework/container.

**Expected result:**

1. One new row in `purchase_orders` with `customer_id = 12`.
2. Two new rows in `order_lines` whose `order_id` is the ID of the newly created Order.
3. Those two rows have `product_id = 7` and `product_id = 9`, respectively.
4. No duplicate Customer or Product rows are created.

Logically, the equivalent SQL is:

```sql
INSERT INTO purchase_orders (order_code, customer_id)
VALUES ('PO-2026-001', 12);

-- Suppose the new Order ID is 100.
INSERT INTO order_lines
    (order_id, product_id, quantity, unit_price)
VALUES
    (100, 7, 2, 890000.00),
    (100, 9, 1, 240000.00);
```

Actual SQL may consist of individual INSERT statements, generated-ID retrieval statements, statement batching, or a different order depending on provider, dialect, and key generation strategy. **Do not rely on illustrative SQL as a guarantee of optimization or ordering.**

### 4.6. No need to call `persist` on each Line when cascade is right

With the graph and mapping above:

```java
em.persist(order);
```

already expresses the intent to persist the root and propagate PERSIST to children. Writing additional calls:

```java
em.persist(first);
em.persist(second);
```

is unnecessary to achieve the goal; while `persist` on a managed entity usually does not require another INSERT, redundant calls blur ownership boundaries. If you choose a convention of **explicitly persisting each child**, you can omit cascade and design the service accordingly; stay consistent.

## 5. Timeline: when are new entities persisted?

Suppose we have constructed the graph:

```java
PurchaseOrder order = new PurchaseOrder("PO-1", managedCustomer);
OrderLine line = new OrderLine(managedProduct, 2, price);
order.addLine(line);
```

Before persist:

```java
em.contains(order); // false.
em.contains(line);  // false.
```

After:

```java
em.persist(order);
```

JPA brings Order and the children in the PERSIST-cascaded relationship into persistence. Once cascade has been executed, they are managed:

```java
em.contains(order); // true.
em.contains(line);  // true.
```

However, **managed does not mean the INSERT has been committed**. With `GenerationType.IDENTITY`, the provider may need to send the INSERT early to obtain the ID; with `SEQUENCE`, the provider can allocate IDs before writing rows. Other pending SQL statements can wait until `flush`.

Observation model:

```text
Java new Order + new Lines
               |
               | em.persist(Order)
               v
PERSIST cascades to Lines
               |
               v
Order / Lines are managed in context
               |
               | em.flush()
               v
ORM sends INSERTs and DB constraints are checked
               |
               | commit
               v
Transaction succeeds: changes are confirmed
```

Do not use `id != null` or `em.contains(entity) == true` as sole proof that the transaction has committed.

## 6. Cascading across multiple levels of the graph

A graph can have multiple levels:

```text
PurchaseOrder (new)
   |
   | cascade PERSIST
   v
OrderLine (new)
   |
   | cascade PERSIST
   v
LineAdjustment (new)
```

`OrderLine` can own `LineAdjustment` items such as line-specific discounts or adjustments:

```java
@Entity
@Table(name = "line_adjustments")
public class LineAdjustment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "line_id", nullable = false)
    private OrderLine line;

    @Column(name = "amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal amount;

    protected LineAdjustment() {
    }

    public LineAdjustment(BigDecimal amount) {
        this.amount = Objects.requireNonNull(amount);
    }

    void setLine(OrderLine line) {
        this.line = line;
    }
}
```

Add to `OrderLine`:

```java
@OneToMany(
    mappedBy = "line",
    cascade = CascadeType.PERSIST
)
private List<LineAdjustment> adjustments = new ArrayList<>();

public void addAdjustment(LineAdjustment adjustment) {
    Objects.requireNonNull(adjustment);
    adjustments.add(adjustment);
    adjustment.setLine(this);
}
```

In this example, `OrderLine` needs imports for `java.util.ArrayList` and `List`; `LineAdjustment` needs JPA, `BigDecimal`, and `Objects` imports.

When creating:

```java
OrderLine line = new OrderLine(product, 2, price);
line.addAdjustment(new LineAdjustment(
    new BigDecimal("-10000.00")));

order.addLine(line);
em.persist(order);
```

JPA can cascade along the chain:

```text
persist(Order)
    |
    +--> persist(Line)
               |
               +--> persist(LineAdjustment)
```

Crucial condition: **every edge that needs PERSIST propagation must declare the appropriate cascade**. If Order → Line has cascade but Line → Adjustment does not, JPA does not infer that Adjustment should be persisted just because the object is in the Java graph.

Furthermore, each level still must set the **owning side** of its associations so foreign keys are valid. When metadata or lifecycle at one level is invalid, flush/commit can fail, and the whole transaction must roll back.

## 7. Adding a new entity to an already managed parent

Not every graph is created all at once. An already saved Order can be loaded and then have a new Line added:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
Product product = em.find(Product.class, productId);

OrderLine line = new OrderLine(
    product, 1, new BigDecimal("120000.00"));

order.addLine(line);
```

Right after calling `addLine`:

- Order is managed if `find` succeeded.
- The newly created Line is initially still a new object.
- Adding to a collection **is not an immediate `EntityManager.persist(line)` call on that line**.

With a `cascade=PERSIST` relationship, JPA applies the PERSIST propagation rule from the managed parent when an appropriate operation takes place (including cascade processing at flush per JPA semantics). Therefore, **do not assume** `em.contains(line)` is already true immediately after `order.addLine(line)`.

If the service wants the exact point when the child enters management to be explicit, you can use:

```java
order.addLine(line);
em.persist(line); // Explicit when adding a child to a managed parent.
```

Alternatively, maintain the convention of cascading from the aggregate root and let the provider handle it per metadata on flush:

```java
order.addLine(line);
em.flush(); // Cascade PERSIST through managed parent per JPA semantics.
```

In both approaches, `line.order` must be set via the helper. When exact control over child state at a given point is needed, **explicit persist** is often easier to reason about. Do not call `contains` right after `List.add` and conclude cascade does not work.

## 8. Relationship types and PERSIST cascade strategies

### 8.1. `@OneToMany`: parent creates children

This is the most natural scenario:

```java
@OneToMany(
    mappedBy = "invoice",
    cascade = CascadeType.PERSIST
)
private List<InvoiceLine> lines = new ArrayList<>();
```

A new Invoice is created with multiple new InvoiceLines; lines belong to the invoice's lifecycle. Invoice and its lines must be saved in the same transaction. For bidirectional mapping, `InvoiceLine.invoice` must be set as the owning side.

### 8.2. `@OneToOne`: new profile dependent on account

For example, a new UserAccount has a new Profile, and Profile only exists alongside Account:

```java
@Entity
public class UserAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(
        cascade = CascadeType.PERSIST,
        optional = false
    )
    @JoinColumn(name = "profile_id", unique = true, nullable = false)
    private UserProfile profile;

    protected UserAccount() {}

    public UserAccount(UserProfile profile) {
        this.profile = Objects.requireNonNull(profile);
    }
}
```

```java
@Entity
public class UserProfile {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String displayName;

    protected UserProfile() {}

    public UserProfile(String displayName) {
        this.displayName = displayName;
    }
}
```

The example uses the corresponding JPA and `java.util.Objects` imports.

```java
UserProfile profile = new UserProfile("An");
UserAccount account = new UserAccount(profile);

em.persist(account); // Can cascade PERSIST to profile.
```

Because Account holds the FK to Profile, the ORM must establish a write order that allows `profile_id` to be valid. With identity generation and a not-null constraint, observe actual SQL on your specific provider; this is a valid design in terms of cascade intent, though schema and DDL must be compatible.

### 8.3. `@ManyToOne`: shared targets usually should not cascade

```java
@Entity
public class Booking {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "venue_id", nullable = false)
    private Venue venue;
}
```

Venue can be used by many Bookings. When creating a new Booking, it is usually best to look up an existing Venue:

```java
Venue venue = em.find(Venue.class, venueId);

if (venue == null) {
    throw new IllegalArgumentException("Venue does not exist");
}

Booking booking = new Booking(venue);
em.persist(booking);
```

If Venue is genuinely new in a venue-creation use case, the service can explicitly call `em.persist(venue)` and then create Booking. Adding `cascade=ALL` from Booking to Venue just to avoid a transient error means deleting a Booking could propagate REMOVE to Venue, which is usually wrong for the domain.

**Technically, cascade PERSIST can be placed on `@ManyToOne`**, but it should only be used when lifecycle ownership warrants it, not because of the reference arrow's direction.

### 8.4. `@ManyToMany`: shared entities need separate resolution

Example BlogPost–Tag:

```java
@ManyToMany
@JoinTable(
    name = "post_tags",
    joinColumns = @JoinColumn(name = "post_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
```

A Tag can be used by many posts. If Tag already exists, look it up or obtain an appropriate managed reference before attaching it to the post. If a new Tag must be created, persist Tag deliberately.

`CascadeType.REMOVE` or `ALL` on a shared many-to-many relationship is usually very dangerous. `CascadeType.PERSIST` alone can be valid when the business allows creating new Tags together with a post, but you still must handle existing/detached Tags, uniqueness, and sharing rules. **Cascade is not a find-or-create/upsert mechanism.**

### 8.5. Summary table

| Relationship | Common new graph | How to use PERSIST cascade? | Notes |
|---|---|---|---|
| `OneToMany` | New Order → new Lines | Usually appropriate from root → children | Synchronize owning side on child when bidirectional |
| `OneToOne` | New Account → new Profile | Appropriate if lifecycle is dependent | Check FK/unique/shared key |
| `ManyToOne` | New Order → new/existing Customer | Usually persist/find Customer separately | Target may be shared |
| `ManyToMany` | New Post → Tags | Consider carefully; do not default to `ALL` | Tags may already exist and be shared |
| Multi-level | Order → Lines → Adjustments | Each edge needs appropriate cascade | One missing link prevents saving the full graph |

## 9. Do not confuse `CascadeType.PERSIST` with other cascade types

### 9.1. Cascade types

| CascadeType | What operation is propagated? | When commonly used |
|---|---|---|
| `PERSIST` | `persist` | Creating a root along with new child entities |
| `MERGE` | `merge` | Copying state of detached/new graph via merge per mapping |
| `REMOVE` | `remove` | Deleting child entities belonging to root's lifecycle |
| `REFRESH` | `refresh` | Reloading state of related entities |
| `DETACH` | `detach` | Detaching related entities from context |
| `ALL` | All of the above operations | Only when the full lifecycle policy applies |

An annotation:

```java
@OneToMany(cascade = CascadeType.PERSIST)
private List<OrderLine> lines;
```

**Does not** mean Lines will automatically be deleted when Order is deleted, merged when Order is merged, or detached when Order is detached. Those operations require different semantics/configurations.

### 9.2. `PERSIST` vs. `MERGE`

`persist(newEntity)` expresses the intent to bring a **new entity** into managed state. `merge(detachedEntity)` copies the state of a detached/new entity onto a **returned managed instance**; the original argument may remain detached.

```java
OrderLine detachedLine = ...;

OrderLine managedCopy = em.merge(detachedLine);

System.out.println(em.contains(detachedLine)); // false for detached input.
System.out.println(em.contains(managedCopy));  // true.
```

If the graph contains an already-saved detached Product and OrderLine has cascade `PERSIST` to Product, persisting a new Order can fail by trying to cascade persist a detached entity. Do not "fix" this by adding `MERGE` and trusting JPA to "guess right" in every case.

In a create-Order use case, **look up the existing managed Product by ID** and attach it to the new OrderLine. When you need to handle a full detached graph, choose `merge` with clear intent and control over data state, cascade, and concurrency.

### 9.3. `PERSIST` vs. `orphanRemoval`

`orphanRemoval=true` is used for `@OneToOne` or `@OneToMany` when a child is removed from the association and **must no longer exist independently**:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

In this mapping:

- `cascade=PERSIST`: persisting Order can create new Lines.
- `orphanRemoval=true`: removing a Line belonging to Order's lifecycle can lead to deleting the Line.
- The two mechanisms serve **two different operations**.

Do not enable orphanRemoval by default just because cascade PERSIST is set. If a Line is allowed to move to another Order or temporarily exist without an Order, orphan deletion policy may not fit. JPA also has limiting rules for orphans in new/detached/removed states; do not rely on "adding then removing a transient object" to conclude the ORM will definitely DELETE a row.

### 9.4. JPA cascade vs. database `ON DELETE CASCADE`

SQL can declare:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

This is a **database referential action when deleting a parent row**, different from JPA's `CascadeType.PERSIST`. A DB delete cascade does not create new child entities; JPA cascade persist does not replace schema FK constraints.

Distinguish:

- **JPA cascade PERSIST:** propagates save operation within the persistence context.
- **JPA cascade REMOVE:** propagates entity deletion per ORM lifecycle.
- **DB ON DELETE CASCADE:** database automatically deletes dependent rows when parent row is deleted.
- **orphanRemoval:** JPA deletes child removed from a lifecycle-owning association.

## 10. Common mistakes when persisting a new graph

### 10.1. Missing cascade: unsaved transient reference

```java
PurchaseOrder order = new PurchaseOrder("PO-2", managedCustomer);
OrderLine line = new OrderLine(managedProduct, 2, price);
order.addLine(line);

// If @OneToMany lacks cascade=PERSIST:
em.persist(order);
em.flush();
```

Order is requested to persist, but the new Line is not necessarily saved. With a bidirectional relationship, Line may not be managed by the ORM and `order_lines` lacks the expected row; with other mappings, the provider may throw an exception due to a transient reference.

Fix: add cascade PERSIST in the right place when Lines truly belong to the graph being created, **or** explicitly persist Line in the service.

### 10.2. Cascade present, but owning side not assigned

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLine> lines = new ArrayList<>();

// Only modifying the inverse collection:
lines.add(line);
```

If `OrderLine.order` remains null, the ORM has no owning-side value to populate `order_id`. With a `NOT NULL` FK, flush can fail; with a nullable FK, Line may be saved but **not linked to Order** in the database.

Fix: have the helper perform both `lines.add(line)` and `line.setOrder(this)`.

### 10.3. Accidental cascade to a shared entity

```java
@ManyToOne(cascade = CascadeType.PERSIST)
private Product product;
```

If Product is an independent existing/detached object, cascading `PERSIST` can cause errors or key conflicts rather than "reusing Product." A new Product with an existing SKU can also violate a unique constraint.

Fix: distinguish creating a Product from selecting an existing Product, and obtain a managed Product when attaching to Line. Cascade only when truly authorized to create the target entity in the same lifecycle.

### 10.4. `detached entity passed to persist` error

A graph received from a client might contain a Product that already has `id=7` but is not managed. If cascade PERSIST goes from OrderLine to Product, the provider may reject persisting the detached Product.

Example:

```java
Product detachedProduct = ...; // From another EntityManager.
OrderLine line = new OrderLine(detachedProduct, 1, price);
order.addLine(line);
em.persist(order);
```

To fix, do not use the raw detached Product as an update source when you only want to reference Product. Replace with:

```java
Product managedProduct =
    em.find(Product.class, detachedProduct.getId());

if (managedProduct == null) {
    throw new IllegalArgumentException("Product does not exist");
}

OrderLine line = new OrderLine(managedProduct, 1, price);
```

In a use case that only assigns an FK, there is no need to merge the entire Product state from an old object. If Product has changes to save, that should be a separately controlled use case.

### 10.5. Having an ID does not mean already persisted

```java
@Entity
public class ExternalIdentity {

    @Id
    private UUID id;

    protected ExternalIdentity() {}

    public ExternalIdentity(UUID id) {
        this.id = Objects.requireNonNull(id);
    }
}
```

A freshly created `new ExternalIdentity(UUID.randomUUID())` already has an ID yet is still transient. Conversely, a detached entity also has an ID. Use `em.contains(entity)` to check current managed status, though `false` alone does not distinguish new from detached.

Do not apply `if (id != null) merge else persist` uniformly to all entities as a universal rule; consider ID strategy, `@Version`, lifecycle, and actual data.

### 10.6. Multi-level relationship missing cascade on one edge

```text
Order --PERSIST--> Line --(no PERSIST)--> Adjustment
```

Persisting Order does not ensure a new Adjustment is persisted. Explicitly choose cascade from Line to Adjustment or persist Adjustment explicitly. Cascade does not "jump across" undeclared associations.

### 10.7. Handling object graph cycles

A bidirectional relationship naturally has a reference cycle:

```text
Order.lines -> Line
Line.order  -> Order
```

That is **not** a reason to avoid bidirectional mapping or indiscriminately add cascade on both sides. JPA manages entity identity/state and thus has mechanisms to handle cyclic graphs when mapped validly.

However, do not mechanically place `ALL` cascade in both directions, as it can propagate unintended operations. For Order–Line, PERSIST from root down to child is usually enough; `Line.order` does not need cascade PERSIST back up to root.

### 10.8. `HashSet` and keys generated after persist

If the child collection is `HashSet<OrderLine>` and the entity implements `hashCode()` using an ID generated after persist, the hash can change while the entity is inside the Set. This causes `remove`/`contains` on the Set to malfunction in Java and becomes hard to diagnose.

Use `List` when ordering/list semantics fit, or design stable equality/hashCode across the identity lifecycle. **Do not mistake a Java collection bug for a JPA cascade bug.**

## 11. Large graphs, performance, and cascade limits

### 11.1. One `persist(root)` call does not mean one SQL statement

If an Order has 500 new Lines, `cascade=PERSIST` asks the ORM to manage 500 new children, yet the database still needs corresponding INSERT operations. Depending on mapping, provider, and JDBC batching, they may be sent as multiple statements or batches; `GenerationType.IDENTITY` can affect batching capability in some providers.

```text
persist(Order)
    |
    +--- 500 OrderLines become managed
                 |
                 v
           INSERT 500 rows
           (batching depends on provider)
```

**Cascade reduces lifecycle boilerplate code**, not database cost.

### 11.2. Batching and generated IDs

When creating many child entities, consider:

- Provider JDBC batch size configuration.
- ID strategy such as `SEQUENCE` and allocation suitable for the DBMS.
- Transaction size to avoid holding massive graphs in memory.
- Observing actual statement counts and round-trips.
- Optimizing write/insert ordering when supported by the provider.

Do not arbitrarily switch `GenerationType.IDENTITY` to `SEQUENCE` just for speed if the database or key conventions do not support it. Schema compatibility outweighs an assumed optimization.

### 11.3. Flush/clear in batches

When batch-processing thousands of graphs:

```java
for (PurchaseOrder order : orders) {
    em.persist(order);

    // At appropriate intervals:
    // em.flush();
    // em.clear();
}
```

`flush` synchronizes pending changes; `clear` detaches all managed entities. Clearing too early while a graph still needs updates turns old objects detached, so subsequent edits are not automatically written. Design batches in chunks with clear transaction boundaries and do not reuse detached references as managed entities.

### 11.4. Cascade does not replace a fetch plan

PERSIST cascade solves **creating new entities**. It does not determine how reading the graph later is optimized. If a screen calls `order.getLines()` for hundreds of Orders, N+1 issues and fetch strategy still need solving with proper queries/DTOs/batch fetching.

Do not turn on `FetchType.EAGER` on every association just to make cascade PERSIST work; fetching and cascading are two separate axes.

## 12. Designing APIs and services to avoid ambiguous graph state

### 12.1. Distinguishing existing entity IDs from data for new entities

Example request:

```json
{
  "orderCode": "PO-2026-001",
  "customerId": 12,
  "lines": [
    {
      "productId": 7,
      "quantity": 2,
      "unitPrice": "890000.00"
    },
    {
      "productId": 9,
      "quantity": 1,
      "unitPrice": "240000.00"
    }
  ]
}
```

This request passes **IDs of existing Customer/Products** and **new data for Order/OrderLines**. The service itself decides which entities to create and which to look up.

Deserializing JSON directly into JPA entities and calling `save` on the graph can cause the application to accidentally create new Customers/Products or merge unwanted fields. Clear DTOs/commands help prevent mixing up transient, detached, and managed states.

### 12.2. Spring service example

Assume using a repository or `EntityManager` in a service transaction:

```java
@Service
public class OrderService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createOrder(CreateOrderCommand command) {
        Customer customer = em.find(
            Customer.class, command.customerId());

        if (customer == null) {
            throw new IllegalArgumentException("Customer does not exist");
        }

        PurchaseOrder order =
            new PurchaseOrder(command.orderCode(), customer);

        for (CreateLineCommand input : command.lines()) {
            Product product = em.find(
                Product.class, input.productId());

            if (product == null) {
                throw new IllegalArgumentException(
                    "Product does not exist: " + input.productId());
            }

            order.addLine(new OrderLine(
                product, input.quantity(), input.unitPrice()));
        }

        em.persist(order);
        em.flush(); // Example: obtain ID/detect sync errors early.
        return order.getId();
    }
}
```

The example assumes `CreateOrderCommand` is a DTO/record with `orderCode()`, `customerId()`, and `lines()`; `CreateLineCommand` has `productId()`, `quantity()`, and `unitPrice()`. Spring `@Service`, `@Transactional`, `@PersistenceContext`, and corresponding imports are required.

**Cascade scope in this service:**

```text
New Order
   |
   +--- PERSIST ---> New Line A
   |
   +--- PERSIST ---> New Line B

Existing Customer / Product: looked up by ID, not re-persisted.
```

Beyond mapping, a real service must verify permission to use Customer/Product, catalog status, price validity, totals, duplicate order codes, and other domain rules.

### 12.3. Spring Data JPA's `save()` still depends on cascade

```java
orderRepository.save(order);
```

does not mean "every object in the graph is guaranteed to be saved." Spring Data JPA chooses persist/merge based on its configured new-entity detection, while propagation across relations still follows JPA metadata.

If the root is new yet the graph contains detached entities or relations missing cascade, `save` can still fail at flush. `saveAndFlush` merely requests an earlier flush; it does not fix the owning side or properly turn shared entities into managed ones.

## 13. Transactions, constraints, and verifying results

### 13.1. Always create graphs inside an appropriately scoped transaction

For interdependent new entities, a transaction ensures atomicity:

```text
Begin transaction
  |
  +--- persist Order
  +--- cascade persist Lines
  +--- flush SQL / validate constraints
  |
  +--- commit succeeds ---> Order and Lines saved together
  |
  +--- error / rollback --> No partial new graph committed
```

If flush fails due to FK/unique/not-null or other persistence errors, roll back the transaction and retry in an appropriate context. Do not attempt to continue committing a failed transaction as if nothing happened.

### 13.2. Necessary constraints

`@ManyToOne(optional=false)` and `@JoinColumn(nullable=false)` describe mandatory relationships in the mapping, yet the schema still needs actual `NOT NULL`/`FOREIGN KEY` constraints. For business keys requiring uniqueness such as `order_code` or `product.sku`, place unique constraints in the database.

Cascade cannot bypass those constraints; every new child must still produce a valid row.

### 13.3. Use `contains` to observe lifecycle, not as a substitute for DB verification

```java
OrderLine line = new OrderLine(product, 2, price);
order.addLine(line);

System.out.println(em.contains(line)); // false while still new.

em.persist(order);

System.out.println(em.contains(line)); // true after cascade PERSIST.
```

A `true` result only proves Line is managed in the current context. It **does not** prove SQL has been committed.

After a successful commit, if you need to verify written data, open a new `EntityManager` to look up Order/Line or use a SQL/JDBC query on the appropriate data source. Calling `find` in the same old context may simply read the managed instance back from L1 cache.

### 13.4. Integration test example across commit boundaries

An independent check can be structured as follows:

```java
EntityManager writer = emf.createEntityManager();
Long orderId;

try {
    writer.getTransaction().begin();

    Customer customer = writer.find(Customer.class, 12L);
    Product product = writer.find(Product.class, 7L);

    PurchaseOrder order =
        new PurchaseOrder("PO-INTEGRATION-1", customer);
    order.addLine(new OrderLine(
        product, 2, new BigDecimal("100000.00")));

    writer.persist(order);
    writer.flush();

    orderId = order.getId();
    writer.getTransaction().commit();
} catch (RuntimeException ex) {
    if (writer.getTransaction().isActive()) {
        writer.getTransaction().rollback();
    }
    throw ex;
} finally {
    writer.close();
}

EntityManager reader = emf.createEntityManager();
try {
    reader.getTransaction().begin();

    PurchaseOrder actual =
        reader.find(PurchaseOrder.class, orderId);

    if (actual == null || actual.getLines().size() != 1) {
        throw new AssertionError("Graph was not saved as expected");
    }

    reader.getTransaction().commit();
} finally {
    reader.close();
}
```

The example uses `RESOURCE_LOCAL` and assumes Customer/Product test data already exists. In an environment with L2 cache enabled, using a new reader avoids stale L1 cache but does not necessarily force a SELECT from the table; when physical SQL verification is needed, bypass the cache or use scalar SQL/JDBC.

The test snippet only illustrates transaction boundaries and graph lifecycle; an application can add rollback handling for the reader if an exception occurs and create isolated test data.

## 14. Special scenarios

### 14.1. Graphs with composite keys and `@MapsId`

Sometimes a child entity has a primary key dependent on its parent, e.g., `OrderLine` identified by `(orderId, lineNumber)`. When using `@EmbeddedId` and `@MapsId`, the relationship to Order participates in Line's identity.

Cascade PERSIST can still bring the new graph into the persistence context, but the ID must be properly populated according to derived identity. A line cannot have a valid key without identifying the parent and the remaining key component.

Do not set a null/unaligned ID and expect cascade to deduce lineNumber or generate an undeclared natural key. Derived identity and cascade cooperate; they do not replace each other.

### 14.2. New entity referenced by multiple nodes

Suppose two Lines reference a newly created `Product`. If Product is legitimately allowed to be created alongside the order, the service can persist Product **once** and use the same managed instance for both Lines.

If Product is cascade-persisted through multiple graph branches, the provider manages the identity of that same instance, yet the application must still avoid creating **two different Product objects with the same business key** and place an appropriate unique constraint. Cascade does not merge distinct object instances merely because their `sku` values match.

### 14.3. Graphs with multiple roots

One transaction might create two Orders sharing a single new Customer. If Customer is truly new and shared, the service should explicitly persist Customer, then create both Orders referencing the same managed Customer:

```java
Customer customer = new Customer("New customer");
em.persist(customer);

PurchaseOrder first = new PurchaseOrder("PO-A", customer);
PurchaseOrder second = new PurchaseOrder("PO-B", customer);

first.addLine(new OrderLine(product, 1, price));
second.addLine(new OrderLine(product, 3, price));

em.persist(first);
em.persist(second);
```

PERSIST cascades from each Order to its Lines. Customer is managed separately, matching its independent lifecycle. Having multiple new graphs does not mean you need a single shared cascade root for every entity.

### 14.4. What happens if a target entity is removed?

If an association from a new graph references an entity currently in the `removed` state, that is not a valid target to treat as "existing and reusable." Depending on cascade, flush, constraints, and provider, the ORM may throw an error or produce unpredictable lifecycle behavior.

Do not use cascade PERSIST to "resurrect" an object that was just deleted without a clear domain workflow. Decide whether a deleted entity may be restored or a new entity with an appropriate identity must be created.

### 14.5. Validation cascade is not persistence cascade

A DTO/entity graph may contain:

```java
@Valid
private List<LineInput> lines;
```

Bean Validation's `@Valid` propagates **data validation**, not `EntityManager.persist`. Similarly, `@NotNull` on an association field does not turn a transient target into a managed one.

Bean Validation, cascade PERSIST, and schema constraints may all be needed together, but they address different responsibilities.

## 15. Quick diagnostic table

| Symptom | Common cause | Resolution |
|---|---|---|
| Order saves, Line has no rows | No cascade PERSIST to Line and no explicit persist | Pick one child-saving strategy |
| Line is INSERTed, but `order_id` is null | Owning side `Line.order` not set | Use helper assigning both sides |
| Transient association error on flush | New target not persisted; missing cascade or persist path | Persist target per lifecycle |
| `detached entity passed to persist` error | Cascade PERSIST reaches object saved in another context | Look up managed instance by ID or merge deliberately |
| Duplicate Product created | Client creates new Product instead of referencing existing one | Use ID/business key, query managed Product, and unique constraint |
| Deleting Order accidentally deletes Customer/Product | Cascade REMOVE/ALL used on shared relation | Limit cascade to actual ownership |
| Only first level saved, Adjustments lost | Missing cascade at Line → Adjustment level | Configure PERSIST on the right edge or persist explicitly |
| Flush violates NOT NULL despite cascade | Owning-side field null or SQL/mapping fails schema | Check relation, FK, nullability, and SQL ordering |
| `contains(line)` still false right after `addLine` | Only Java collection changed, cascade/persist not executed yet | Distinguish `add` from `persist`/`flush` |
| Has ID yet INSERT never happens | Object has assigned ID but is still transient, or detached flow | Verify lifecycle and transaction |
| Test reading same object passes, yet DB lacks row | Asserted only on managed object or transaction rolled back | Commit and verify using a new context/SQL |
| Bulk INSERTs too slow | Large graph, many statements, suboptimal generator/batch | Measure SQL/round-trips, batching, chunking, ID strategy |
| Unique violation when creating Tag/Product | Object with duplicate business key or race condition | Controlled lookup/create and DB constraints |
| `orphanRemoval` deletes Line when intending to switch owner | Lifecycle ownership mismatches business rules | Re-evaluate orphanRemoval; do not transfer orphans arbitrarily |

## 16. Practice exercises

### Exercise 1 — Saving a new Order with two new Lines

Create `PurchaseOrder` and `OrderLine` as in Section 4, configuring `cascade=PERSIST` on `PurchaseOrder.lines`. Load existing Customer/Product via `find`, create Order/Lines, call `order.addLine`, then `em.persist(order)`.

Observe which entities become managed and the actual `INSERT` statements. After commit, use a new context to inspect FKs in `order_lines` and verify Customer/Product had no extra INSERTs.

### Exercise 2 — Intentionally omitting the owning side

Try replacing `addLine` with a snippet that only adds to the collection:

```java
order.getLines().add(line); // Illustrates omitting setOrder.
```

If the API returns a read-only collection as in the example, write a separate test helper to reproduce mutating the inverse side without setting the owning side. Observe the SQL and FK error. Explain why cascade PERSIST can work while the relationship remains broken.

### Exercise 3 — Removing cascade PERSIST

Keep the helper setting `line.order`, but remove `cascade=PERSIST` from `@OneToMany`. Persist Order, flush, and check Line. Then try calling `em.persist(line)` explicitly and compare results.

Distinguish **saving an entity** from **setting a foreign key**.

### Exercise 4 — Multi-level cascade

Add `LineAdjustment` dependent on `OrderLine`. Enable PERSIST on both Order → Line and Line → Adjustment, then create all three levels before `em.persist(order)`.

Remove cascade on the second level to observe the graph not saving completely. Compare the reason against the cascade path diagram.

### Exercise 5 — New Customer and existing Customer

Create two use cases:

1. Create a new Customer and then a new Order in the same transaction using explicit persist for Customer.
2. Create a new Order for an existing Customer using `em.find`.

Explain why `CascadeType.ALL` should not be added to `Order.customer` just to combine the two use cases.

### Exercise 6 — ManyToMany with shared Tag

Create two posts with an existing Tag. Save the posts and join table. Try enabling cascade PERSIST and passing a detached Tag into a new Post.

Observe the error and analyze why you need to look up a managed Tag and protect uniqueness. Do not use cascade REMOVE for shared entities.

### Exercise 7 — Adding a child to a managed parent

Load an existing Order from the database and add a new Line. Check `em.contains(line)` right after Java `addLine`, after explicit `em.persist(line)`, and after flush in the cascade approach.

Explain when JPA performs PERSIST cascade and why a collection call is not an EntityManager command.

### Exercise 8 — Flush differs from commit

Create Order and Line, call `em.persist(order)`, then `em.flush()`. Check managed status; then roll back. Open a new EntityManager to query.

Explain why `contains=true` and an assigned ID do not guarantee committed data.

### Exercise 9 — Removing a child and orphanRemoval

Save Order and Line, then remove Line from Order under two mappings:

- `cascade=PERSIST`, `orphanRemoval=false`.
- `cascade=PERSIST`, `orphanRemoval=true`.

Observe the difference when the child is managed and the relation is validly changed. Explain why cascade PERSIST only pertains to **creation**, not **deletion** rules.

### Exercise 10 — Testing a large graph

Create 500 new OrderLines under one Order. Monitor INSERT count, round-trips, ID generation, and flush time. Try configuring batching suitable for your provider/database; compare based on actual logs/metrics rather than assuming "one persist" equals "one SQL statement."

## 17. Key takeaways

**`CascadeType.PERSIST` propagates the persist operation across configured associations, especially useful when creating an aggregate consisting of a root and multiple new child entities.** With `PurchaseOrder → OrderLine`, you only need to persist Order if Lines belong to Order's lifecycle and the mapping declares appropriate cascade PERSIST.

However, **cascade does not automatically set foreign keys**: in bidirectional relationships, you must synchronize the owning side such as `OrderLine.order`. Nor does it **look up existing entities**, **upsert**, **turn detached into managed by persisting**, or **replace transactions/constraints**.

When designing a new graph, split objects into **new entities to save with the root** and **existing independent entities to reference**. Cascade PERSIST along lifecycle-owning edges; use `find`/managed references or explicit persist for shared targets; avoid habitual REMOVE/ALL cascades. Finally, flush and commit inside a valid transaction, then verify written data via an appropriate read to confirm both entities and associations.
