# Association Entities When a Relationship Has Its Own Attributes or Rules in Hibernate ORM

## 1. The problem: a many-to-many relationship is more than two foreign keys

Suppose a sales system has two independent entities:

- **PurchaseOrder**: an order, with order code, customer, timestamp, and status.
- **Product**: a product, with SKU, name, current price, and stock.

An order contains many products; a product appears in many orders. Looking **only** at relationship cardinality, we have a many-to-many relationship:

~~~mermaid
erDiagram
    PURCHASE_ORDERS }o--o{ PRODUCTS : contains
~~~

Initially, a simple join table might look like this:

~~~sql
CREATE TABLE order_products (
    order_id   BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    PRIMARY KEY (order_id, product_id)
);
~~~

However, real ordering business logic needs to answer other questions:

- **How many** units of the product were ordered?
- What was the **unit price at the time of purchase**, even after the product price list changes?
- Does each line have its own discount, tax, return status, or notes?
- Can the same product be added twice to the same order?
- When an order is deleted, are the line items deleted? When a line item is deleted, must the product NOT be deleted?
- Can the quantity be modified after the order is confirmed?

Data such as **quantity**, **unitPrice**, and the rules above belong to **the relationship between the order and the product**, not solely to the product table or the order table.

That is when we move from a direct many-to-many relationship to an **association entity** (also called a *join entity*): **OrderItem**, or an order line.

~~~mermaid
erDiagram
    PURCHASE_ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    PURCHASE_ORDERS {
        bigint id PK
        bigint customer_id FK
        varchar status
        timestamp placed_at
    }
    ORDER_ITEMS {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        integer quantity
        decimal unit_price
    }
    PRODUCTS {
        bigint id PK
        varchar sku
        decimal current_price
    }
~~~

An association entity is not a trick to dodge annotation difficulties. It is a modeling decision: **the fact that a product belongs to an order has itself become an object with its own data and rules**.

### Objectives

After this lesson, you can:

1. Recognize when a join table should become an independent entity.
2. Convert a many-to-many relationship into two many-to-one relationships and the corresponding one-to-many mapping using Jakarta Persistence/Hibernate.
3. Choose an auto-generated primary key or composite key for the association entity while enforcing unique constraints in the database.
4. Design constructors, helper methods, cascade, and orphan removal matching the lifecycle.
5. Persist point-in-time business values and modify associations safely inside transactions.
6. Query, paginate, control lazy loading, and handle concurrent updates.
7. Test relationship-specific rules against a real database.

Examples use Java 17+, Jakarta Persistence API (package **jakarta.persistence**) with Hibernate ORM 6.x and Spring Data JPA. Most concepts also apply when using Hibernate directly; exact SQL behavior depends on version, dialect, and mapping.

## 2. Distinguishing three ways to represent a link

| Mapping approach | Relationship data | When appropriate | Points to watch |
|---|---|---|---|
| Direct **@ManyToMany** | Usually only the foreign-key pair | Two independent entities, very simple link, no custom business rules | No entity representing each join row; hard to extend when the relationship gains attributes |
| **@OneToMany / @ManyToOne** via association entity | Foreign keys + attributes such as quantity, start date, status | Link has its own data, rules, history, or lifecycle | Clear entity and transaction boundaries; must choose cascade and identity |
| **@ElementCollection** with embeddable/value | Values belonging to owner's lifecycle, no independent entity identity | Small value sets such as tags or simple addresses | Unsuitable when link rows must reference two independent entities and carry custom identity/rules |

Another easy-to-recognize example is the relationship between **Student** and **Course**. If you only need to know which courses a student enrolled in, direct many-to-many may suffice. Once you must store **enrolledAt**, **progress**, **grade**, **status**, and a rule like “may only re-enroll if the previous attempt was cancelled”, the link now has its own business logic: an **Enrollment** entity is the natural choice.

Similarly, for **User** and **Team**, a **Membership** entity can store role, join date, inviter, pending approval status, and leave timestamp.

**Signal to create an association entity:** you start talking about *an enrollment*, *an order line*, *a membership*, or *a registration* as a thing in the domain story.

## 3. Relational model for the order example

Let us agree on one simple rule for learning:

> Within a single order, the same product appears on **at most one line**. When a customer buys more of that product, the application increments quantity on the existing line.

With this rule, **(order_id, product_id)** is unique. Each line has its own **id** for convenient editing/deletion, API referencing, and adding future business features.

### 3.1. Proposed SQL schema

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    current_price NUMERIC(19, 2) NOT NULL CHECK (current_price >= 0),
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(24) NOT NULL,
    placed_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT uq_order_item_product UNIQUE (order_id, product_id)
);

CREATE INDEX idx_orders_customer_date
    ON purchase_orders(customer_id, placed_at);
CREATE INDEX idx_order_items_order
    ON order_items(order_id);
CREATE INDEX idx_order_items_product
    ON order_items(product_id);
~~~

In a real system, DDL is managed via versioned migrations (Flyway or Liquibase). The example above targets PostgreSQL; identity syntax, timezone-aware timestamps, and check constraints vary across DBMSs. Do not re-run this DDL on a schema that already contains those tables.

A few important points:

- **order_items.order_id** is a mandatory foreign key: a line cannot exist without belonging to an order.
- **order_items.product_id** references an independently existing Product: deleting a line **must not delete the Product**.
- **order_items.unit_price** is the **locked-in price of the order line**, not read from current_price when displaying historical orders.
- **UNIQUE(order_id, product_id)** enforces the “one product, one line per order” rule at the database level, even when two requests race.
- **CHECK(quantity > 0)** and **CHECK(unit_price >= 0)** guard correctness even when writers are not Hibernate.
- **order_items.id** is a stable identifier for a line throughout its business life.

Suppose product KB-01 initially costs 250,000 VND, and a customer orders two units. Later the store changes the price to 300,000 VND. The old order line must retain **quantity = 2, unit_price = 250000** and its line total must remain **500,000 VND**.

### 3.2. Is an order line a separate entity or just a value?

In an order, a line item usually has:

- Identity used for changing quantity, partial refunds, or storing audits.
- Relationship to an independent Product.
- Its own status/locked-price rules.
- Composite constraints with order and product.

That is why we use **@Entity OrderItem** rather than stuffing a list of product codes or an **@ElementCollection** of quantities. **OrderItem** can still be a *child entity inside the PurchaseOrder aggregate*: having its own ID **does not mean** it must exist independently after the order is deleted.

## 4. Avoid direct many-to-many mapping when the join table has attributes

A simple mapping:

~~~java
@ManyToMany
@JoinTable(
    name = "order_products",
    joinColumns = @JoinColumn(name = "order_id"),
    inverseJoinColumns = @JoinColumn(name = "product_id")
)
private Set<Product> products = new HashSet<>();
~~~

Ordinarily represents the set of Products linked to the order. It has no direct place to hold quantity, unitPrice, or return status for **each pair** (order, product). If you add a **quantity** column to the join table while keeping only the mapping above, Hibernate will not automatically turn that column into a property of Product nor manage it automatically.

The proper way is turning the join table into an entity:

~~~text
PurchaseOrder (1) ---- (N) OrderItem (N) ---- (1) Product
~~~

In Java, each OrderItem has **two @ManyToOne**:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;

@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;
~~~

At the same time, PurchaseOrder can have **@OneToMany(mappedBy = "order")** to traverse its lines. Looking at the database, many lines belong to the same order and many different lines can reference the same product. Overall it still models a many-to-many relationship at the domain level, without using the **@ManyToMany** annotation directly.

## 5. Mapping the four entities with JPA/Hibernate

The classes below belong to the same example package **com.example.shop.domain**; imports go at the top of each respective file. They use field access (**@Id** placed on fields), **protected** no-argument constructors, **private** fields, and meaningful business methods.

### 5.1. Customer: customer

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 255)
    private String email;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    protected Customer() {}

    public Customer(String email, String fullName) {
        this.email = Objects.requireNonNull(email);
        this.fullName = Objects.requireNonNull(fullName);
        if (email.isBlank() || fullName.isBlank()) {
            throw new IllegalArgumentException("Invalid customer information");
        }
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getFullName() { return fullName; }
}
~~~

In this example we do not add a reverse **Customer.orders** collection if no use case needs it yet. Every bidirectional association increases the state that must be synchronized in Java; only map directions that are genuinely useful.

### 5.2. Product: independent product catalog

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 64)
    private String sku;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(name = "current_price", nullable = false, precision = 19, scale = 2)
    private BigDecimal currentPrice;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Version
    private long version;

    protected Product() {}

    public Product(String sku, String name, BigDecimal currentPrice,
                   int stockQuantity) {
        this.sku = Objects.requireNonNull(sku);
        this.name = Objects.requireNonNull(name);
        changePrice(currentPrice);
        if (stockQuantity < 0) {
            throw new IllegalArgumentException("Invalid stock quantity");
        }
        this.stockQuantity = stockQuantity;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.currentPrice = newPrice;
    }

    public void decreaseStock(int quantity) {
        if (quantity <= 0 || quantity > stockQuantity) {
            throw new IllegalStateException("Insufficient stock or invalid quantity");
        }
        stockQuantity -= quantity;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getCurrentPrice() { return currentPrice; }
    public int getStockQuantity() { return stockQuantity; }
}
~~~

**Product has an independent lifecycle** from orders. Do not place CascadeType.REMOVE from OrderItem to Product. The current price is merely copied into the order line at line creation time, after which the line stores its own historical price.

### 5.3. PurchaseOrder: aggregate root containing order lines

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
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

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderItem> items = new ArrayList<>();

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private OrderStatus status = OrderStatus.DRAFT;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer, Instant placedAt) {
        this.customer = Objects.requireNonNull(customer);
        this.placedAt = Objects.requireNonNull(placedAt);
    }

    public void addItem(Product product, int quantity) {
        requireDraft();
        Objects.requireNonNull(product);
        if (product.getId() == null) {
            throw new IllegalArgumentException("Product must already exist");
        }
        boolean exists = items.stream().anyMatch(item ->
            item.getProduct().getId().equals(product.getId()));
        if (exists) {
            throw new IllegalArgumentException("Product already in order");
        }
        items.add(new OrderItem(this, product, quantity,
                                product.getCurrentPrice()));
    }

    public void removeItem(OrderItem item) {
        requireDraft();
        if (items.remove(item)) {
            item.detachFromOrder();
        }
    }

    public void confirm() {
        requireDraft();
        if (items.isEmpty()) {
            throw new IllegalStateException("Cannot confirm an empty order");
        }
        status = OrderStatus.CONFIRMED;
    }

    void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is no longer in draft state");
        }
    }

    public BigDecimal getTotal() {
        return items.stream()
            .map(OrderItem::getLineTotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public Instant getPlacedAt() { return placedAt; }
    public List<OrderItem> getItems() {
        return Collections.unmodifiableList(items);
    }
}
~~~

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}
~~~

Here **PurchaseOrder** controls the lifecycle of OrderItem:

- **cascade = ALL**: when persisting/removing the order per entity lifecycle, lines can receive the corresponding cascade.
- **orphanRemoval = true**: when a line no longer belongs to the order's collection, Hibernate deletes the OrderItem itself at flush.
- **mappedBy = "order"**: foreign key **order_items.order_id** is managed by **OrderItem.order**.
- Do not cascade from PurchaseOrder to Customer or Product, because those entities are independent and may be referenced by many orders.

Exposing a read-only list via **Collections.unmodifiableList** prevents external code from mutating the collection arbitrarily, while Hibernate still retains and manages the internal collection in the **items** field. Helper methods perform modifications on the existing collection.

### 5.4. OrderItem: association entity with its own rules

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "order_items",
       uniqueConstraints = @UniqueConstraint(
           name = "uq_order_item_product",
           columnNames = {"order_id", "product_id"}
       ))
public class OrderItem {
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

    @Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderItem() {}

    OrderItem(PurchaseOrder order, Product product,
              int quantity, BigDecimal unitPrice) {
        this.order = Objects.requireNonNull(order);
        this.product = Objects.requireNonNull(product);
        if (quantity <= 0 || unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public void changeQuantity(int newQuantity) {
        order.requireDraft();
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.quantity = newQuantity;
    }

    void detachFromOrder() {
        this.order = null;
    }

    public BigDecimal getLineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
~~~

**OrderItem** has:

- An ID and two foreign keys, showing it is **a row with identity**, not just a collection reference.
- Attributes of the link: quantity and unitPrice.
- Validation rules checking quantity > 0 and unitPrice >= 0.
- Business rule: quantity may only change while the order is **DRAFT**.
- Method getLineTotal calculated from the **locked-in price**.

The **detachFromOrder()** method is only called in the context of **orphanRemoval = true**, when the line has been removed from the parent collection and is going to be deleted. Although the **order** field temporarily holds null in the object graph, the intent is to **DELETE the row**, not to save a row with **order_id = NULL**. If changing the design so OrderItem exists independently, remove this pattern and redefine ownership, nullability, and cascade.

## 6. Owning side and bidirectional helper methods

In JPA, only one side controls the foreign key of a bidirectional relationship.

~~~text
PurchaseOrder.items  @OneToMany(mappedBy = "order")  -> inverse side
OrderItem.order      @ManyToOne + @JoinColumn        -> FK owning side
~~~

Therefore, the following operation easily leaves the object graph inconsistent:

~~~java
// Avoid exposing mutation like this:
order.getItems().add(item);
// If item.order is not set -> owning side relationship is wrong.
~~~

The **addItem()** helper method in the example constructs OrderItem with **order = this** before adding it to the collection. On removal, the helper removes it from the collection and marks it as no longer belonging to the owner.

In the case of **changing the product on a line**, do not arbitrarily write **item.product = anotherProduct**. That changes the identity of the link and can violate the unique constraint. In many domains, a clearer approach is removing the old line and adding a new line, or providing a dedicated business method with status/locked-price checks.

With a **unidirectional relationship**, you can also keep only OrderItem.order without PurchaseOrder.items, and query OrderItems by orderId. Choose this when the collection can grow very large or when operating over the aggregate graph is unnecessary; lifecycle rules then move into the service/repository rather than relying on orphanRemoval on a collection.

## 7. SQL generated when creating, updating, and deleting links

Suppose a new order has two lines: keyboard **2 × 250,000** and mouse **1 × 120,000**.

### 7.1. Creating

The SQL statements may take the form:

~~~sql
INSERT INTO purchase_orders
    (customer_id, placed_at, status, version)
VALUES (?, ?, 'DRAFT', 0);

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price)
VALUES (?, ?, 2, 250000.00);

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price)
VALUES (?, ?, 1, 120000.00);
~~~

With IDENTITY, Hibernate may have to execute the insert to obtain the order ID before inserting the lines. Exact ordering is influenced by the ID allocation mechanism and action queue; the illustration above expresses FK dependency, not a literal SQL guarantee across all dialects.

### 7.2. Updating a line's quantity

~~~java
item.changeQuantity(3);
~~~

Within a transaction on a managed entity, dirty checking can emit:

~~~sql
UPDATE order_items
SET quantity = ?
WHERE id = ?;
~~~

There is no need to delete the old line or update Product just because ordered quantity changed. The line total is recomputed from quantity and unitPrice. If **@Version** is added to OrderItem, the SQL UPDATE also checks version and increments version for optimistic locking.

### 7.3. Removing a line with orphan removal

~~~java
order.removeItem(item);
~~~

Hibernate can emit:

~~~sql
DELETE FROM order_items WHERE id = ?;
~~~

There is **no** reason to emit:

~~~sql
DELETE FROM products WHERE id = ?;
~~~

Product remains intact and can be referenced in many other orders.

### 7.4. Deleting the whole order

When the application deletes an order with cascade remove to OrderItem, Hibernate can delete the associated lines first and then delete the parent, satisfying foreign key constraints:

~~~sql
DELETE FROM order_items WHERE id = ?;
DELETE FROM order_items WHERE id = ?;
DELETE FROM purchase_orders WHERE id = ?;
~~~

Database **ON DELETE CASCADE** can alter the SQL the ORM needs to send if configured appropriately, though callbacks/caches/deletion strategies are a separate concern. For confirmed orders, real applications usually **do not physically delete** them in order to preserve history; instead they change status and handle refunds/restocking per business rules.

### 7.5. Without orphanRemoval

If you only remove an element from **@OneToMany(mappedBy = "order")** without changing OrderItem.order, Hibernate may not update the FK because you only modified the inverse side. If you explicitly set **order = null** and the order_id column allows NULL, the ORM may emit **UPDATE order_items SET order_id = NULL** rather than deleting the entity.

Because our order model does not allow lines to stand alone and the foreign key is **NOT NULL**, orphan removal has the right semantics. Do not use orphanRemoval if a child can move to another parent or live independently.

## 8. Primary key of the association entity: auto-generated ID or composite key?

There are two common design approaches; both are valid when suited to the business rules.

### 8.1. Surrogate key: OrderItem.id

~~~text
order_items
  id          PK
  order_id    FK
  product_id  FK
  quantity
  unit_price
  UNIQUE(order_id, product_id)
~~~

Advantages:

- APIs, logs/audits, refunds, and other tables can reference the line by a stable ID.
- Easy to extend with additional attributes and history on the entity.
- No need to place two foreign keys into an **@EmbeddedId**.
- Java code with **@GeneratedValue** and **@ManyToOne** is relatively easy to read.

Drawbacks:

- Requires an extra ID column.
- An auto-generated ID **does not replace UNIQUE(order_id, product_id)**; forgetting the unique constraint lets the application save duplicate product lines in a single order.

This is the choice used throughout the lesson.

### 8.2. Composite key: (order_id, product_id)

If the identity of each link is truly just the `(order, product)` pair, you can use **@EmbeddedId** and **@MapsId**.

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderItemId implements Serializable {
    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "product_id")
    private Long productId;

    protected OrderItemId() {}

    public OrderItemId(Long orderId, Long productId) {
        this.orderId = Objects.requireNonNull(orderId);
        this.productId = Objects.requireNonNull(productId);
    }

    public Long getOrderId() { return orderId; }
    public Long getProductId() { return productId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderItemId that)) return false;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(productId, that.productId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, productId);
    }
}
~~~

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "order_items")
public class OrderItemWithCompositeId {
    @EmbeddedId
    private OrderItemId id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @MapsId("productId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderItemWithCompositeId() {}

    public OrderItemWithCompositeId(PurchaseOrder order, Product product,
                                    int quantity, BigDecimal unitPrice) {
        this.order = Objects.requireNonNull(order);
        this.product = Objects.requireNonNull(product);
        if (order.getId() == null || product.getId() == null) {
            throw new IllegalArgumentException("Order and product IDs are required");
        }
        if (quantity <= 0 || unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line data");
        }
        this.id = new OrderItemId(order.getId(), product.getId());
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }
}
~~~

This snippet illustrates **an alternative** to the surrogate-ID OrderItem class shown earlier; do **not** map both classes to the same table simultaneously in one application. If choosing a composite key, replace the mapping and schema consistently.

**@MapsId("orderId")** means the foreign key from the `order` field simultaneously supplies the **orderId** part of the embedded ID; similarly for `productId`. In the example, the constructor requires `order` and `product` **to already have IDs**, so this constructor cannot be used verbatim to cascade-persist a brand-new order that does not yet have an ID. If you want cascading with deferred generated IDs, design the persist sequence/derived identifier mapping appropriately and verify on your actual Hibernate version.

**When is a composite key inconvenient?**

- The relationship needs multiple instances between the same two parties (e.g., the same product ordered on multiple lines with different promotions): the `(order, product)` pair is no longer unique.
- One end of the pair can change in business logic: changing the primary key means changing identity.
- The association entity needs to be referenced from other tables via a simple ID.

Conversely, for a Membership table with only **one** membership per `(team, user)` pair at a time and no need for an independent ID, a composite key can be very natural. Either way, **composite key equals/hashCode** must rely on stable key components.

## 9. Identity, equals/hashCode, and Java collections

When using an auto-generated ID, OrderItem does not have an ID upon creation. If **equals/hashCode** only relies on the ID and the hash code changes from null to a number after persist, an object placed in a **HashSet** can become difficult to find/remove.

Hence in the example we use **List<OrderItem>** and do not write entity equality solely on ID. Elements are added and removed via object reference within a persistence context, or looked up by ID and removed via helpers.

A few practical rules:

- If using **Set<OrderItem>**, design equality around stable identity, considering Hibernate proxies, transient entities, and when IDs are generated.
- Do not apply Lombok **@Data** indiscriminately on entities with bidirectional relationships: generated **equals**, **hashCode**, and **toString** may traverse lazy relationships, create cycles, or emit SQL.
- Do not base **equals/hashCode** on quantity or unitPrice, as those are mutable data that do not make the entity a different row.
- With **@EmbeddedId**, build equals/hashCode from immutable key components.
- Do not assume an unallocated database ID in constructors/factories for new entities.

Choosing List over Set in the example also preserves in-Java order during manipulation, but **does not automatically create persistent ordering in SQL**. If the business needs reorderable indices, design **@OrderColumn** or a separate order column while understanding the resulting UPDATEs.

## 10. Order creation service: purposeful transactions and cascades

A simple set of repositories:

~~~java
package com.example.shop.application;

import com.example.shop.domain.*;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {}
public interface ProductRepository extends JpaRepository<Product, Long> {}
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {}
~~~

Place each **public** interface in its own Java file in a real project; they are grouped above for easier signature inspection. Order creation DTOs:

~~~java
package com.example.shop.application;

import java.util.List;

public record OrderLineInput(Long productId, int quantity) {}
public record CreateOrderInput(Long customerId, List<OrderLineInput> lines) {}
~~~

Service:

~~~java
package com.example.shop.application;

import com.example.shop.domain.*;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final PurchaseOrderRepository orders;

    public OrderApplicationService(CustomerRepository customers,
                                   ProductRepository products,
                                   PurchaseOrderRepository orders) {
        this.customers = customers;
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public Long createDraft(CreateOrderInput input) {
        if (input == null || input.customerId() == null
                || input.lines() == null || input.lines().isEmpty()) {
            throw new IllegalArgumentException("Order must have line items");
        }

        Customer customer = customers.findById(input.customerId())
            .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

        PurchaseOrder order = new PurchaseOrder(customer, Instant.now());
        Set<Long> seenProductIds = new HashSet<>();

        for (OrderLineInput line : input.lines()) {
            if (line == null || line.productId() == null
                    || line.quantity() <= 0
                    || !seenProductIds.add(line.productId())) {
                throw new IllegalArgumentException("Invalid or duplicate line item");
            }
            Product product = products.findById(line.productId())
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));
            order.addItem(product, line.quantity());
        }

        return orders.save(order).getId();
    }
}
~~~

**@Transactional** wraps the entire use case: finding the customer, validating each product, locking in prices, and creating the order and OrderItems. If any line is invalid, a runtime exception rolls back the transaction under Spring's default rules; no partially written order exists.

**orders.save(order)** saves the aggregate and new OrderItems via **cascade = ALL**. Customer and Product were queried inside the transaction, so there is no need to cascade persist them.

In this example, **createDraft does not deduct stock yet**. You might lock in the price at draft creation and deduct stock on confirmation. Another application might lock prices only at checkout; that is a business decision to clarify. If prices must be refreshed before confirmation, provide an explicit business method and audit that decision.

### 10.1. Why are both Java validation and DB constraints needed?

The service checks for duplicate `productId` to return a clear error. Yet two concurrent requests can still create duplicate data without a constraint. **UNIQUE(order_id, product_id)** is the final safeguard at the DB, while Java validation expresses the rule and provides friendly error messages.

Do not treat **@Column(nullable=false)** as a replacement for validation or migration-deployed constraints. Likewise, **@UniqueConstraint** is mapping metadata; the actual schema must have the unique constraint.

## 11. Changing quantity and deleting a line by ID

When an API receives a request to update quantity, do not merge a detached OrderItem containing only ID and quantity directly, as missing order/product/unitPrice fields can accidentally copy nulls.

Instead, load the **managed PurchaseOrder** and locate the right line within the aggregate:

~~~java
@Transactional
public void changeQuantity(Long orderId, Long itemId, int newQuantity) {
    PurchaseOrder order = orders.findById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));

    OrderItem item = order.getItems().stream()
        .filter(i -> i.getId().equals(itemId))
        .findFirst()
        .orElseThrow(() -> new IllegalArgumentException("Line does not belong to order"));

    item.changeQuantity(newQuantity);
    // Dirty checking updates the order_items row at flush/commit.
}
~~~

This is an **additional method** on OrderApplicationService, using the same **orders** field declared earlier. The quantity-update method resides on OrderItem but checks the order's status. Because **order.getItems()** is accessed inside the transaction, the LAZY collection can be loaded safely.

To delete:

~~~java
@Transactional
public void removeLine(Long orderId, Long itemId) {
    PurchaseOrder order = orders.findById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));

    OrderItem item = order.getItems().stream()
        .filter(i -> i.getId().equals(itemId))
        .findFirst()
        .orElseThrow(() -> new IllegalArgumentException("Line does not belong to order"));

    order.removeItem(item);
    // orphanRemoval = true -> deletes OrderItem at flush.
}
~~~

**Benefit of membership verification:** a customer cannot request updating/deleting another order's line simply by guessing an itemId. In a real application, the service should also verify the current user is authorized to modify the order.

If the collection has very many lines, loading all of them to find one item can be costly. In that case consider a repository query **findByIdAndOrderId**, still verifying aggregate boundaries and handling orphan/cascade/persistence context consistently. That is a targeted optimization, not an excuse for indiscriminate native DELETEs since bulk DML bypasses certain entity callbacks and managed state.

## 12. Historical price and total calculation: attributes of the relationship

Suppose:

| Product | Current price at order time | Quantity | Stored unit price | Line total |
|---|---:|---:|---:|---:|
| KB-01 | 250,000 | 2 | 250,000 | 500,000 |
| MS-02 | 120,000 | 1 | 120,000 | 120,000 |
| **Order total** | | | | **620,000** |

After Product KB-01's price rises to 300,000, **OrderItem.unitPrice remains 250,000**. If the invoice were rendered from `Product.currentPrice`, the order total would change to 720,000 even though the customer bought nothing more.

This need for **a price belonging to a specific transaction** is the strongest illustration for an association entity.

If the domain involves discounts, taxes, or currencies, decide where to store them appropriately:

- **discountAmount** on OrderItem when discounts apply per line.
- **taxRate/taxAmount** on the line when the tax determined at transaction time must be preserved instead of reading current tax rates.
- **currency** on order or line depending on whether one order permits multiple currencies. If multi-currency, do not add BigDecimals of different currencies directly.
- **refundQuantity** and return history may warrant a dedicated **ReturnLine** entity pointing to OrderItem rather than overwriting the original transaction's quantity.

For money, use **BigDecimal** and SQL **NUMERIC/DECIMAL** types, never float/double to represent monetary amounts. Express calculations and rounding rules via a clear business API.

## 13. When does an attribute belong on Product, Order, or OrderItem?

A useful test: **If the same product appears in two different orders, can this attribute differ?**

| Attribute | Suitable entity | Reason |
|---|---|---|
| SKU, catalog name, current price | Product | Attribute of the product currently being sold |
| Ordering customer, creation time, overall status | PurchaseOrder | Attribute of the whole order |
| Quantity of the product in the order | OrderItem | Attribute of the order–product pair |
| Locked-in unit price | OrderItem | Can differ between two orders even for the same Product |
| Line-specific discount | OrderItem | Depends on promotions/conditions at order time |
| Order total amount | PurchaseOrder (computed from items or snapshot per domain) | Aggregation of lines |
| Warranty expiration of a specific physical unit | Possibly a SerialNumber/ShipmentItem entity | If tracking individual units, one aggregated-quantity OrderItem may not suffice |

You do not have to push every attribute onto the association entity. If the **product name at purchase time** must be preserved for legal invoicing, you can store a product-name snapshot on OrderItem or a separate invoice snapshot. Without that requirement, the name can be read via Product; the policy must be decided consistently.

## 14. Choosing lifecycle boundaries and cascade

Ask: **if the link is removed, what must remain alive?**

| Relationship | When link is removed | Appropriate cascade/orphan |
|---|---|---|
| PurchaseOrder → OrderItem | Order line is no longer valid | Can use cascade persist/remove and orphanRemoval |
| OrderItem → Product | Product still exists in catalog | Do NOT cascade remove Product |
| PurchaseOrder → Customer | Customer still exists | Do NOT cascade remove Customer |
| Team → Membership | Membership expires or is deleted per policy | Depends on audit/soft-delete policy |
| Membership → User | User still exists | Do NOT cascade remove User |
| Course → Enrollment | Enrollment may need to retain grade history | Can use status/soft delete instead of physical deletion |

**orphanRemoval** suits children whose lifecycle depends on the owner and **truly must be deleted** when removed. If order, payment, discount, or membership history must retain an audit trail, mark statuses like **CANCELLED**, **INACTIVE**, **REVOKED** instead of deleting rows. In that case do not use orphanRemoval as a business cancellation operation.

Furthermore, **CascadeType.REMOVE** and **orphanRemoval** are not synonymous:

- CascadeType.REMOVE propagates deleting the parent to cascaded children.
- orphanRemoval can delete a child removed from the parent's relationship even when the parent is not deleted.
- Foreign key **ON DELETE CASCADE** is a DB mechanism; it does not automatically fire JPA lifecycle callbacks for every DB-deleted row.

With shared entities like Product, configuring **CascadeType.ALL** on OrderItem.product is dangerous because it includes REMOVE. Do not use cascade out of habit just to save a few repository calls.

## 15. Querying association entities with JPQL

### 15.1. Reading details of a single order

In PurchaseOrderRepository, we can add a query:

~~~java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.Optional;

@Query("""
    select distinct o
    from PurchaseOrder o
    join fetch o.customer
    left join fetch o.items item
    left join fetch item.product
    where o.id = :id
    """)
Optional<PurchaseOrder> findDetailById(@Param("id") Long id);
~~~

For the **single-order detail** use case, fetch-joining the collection can be appropriate to load the order, customer, items, and products needed by the screen. Then transform the entity into a DTO **inside the service transaction**:

~~~java
public record OrderLineView(
    Long itemId,
    String sku,
    String productName,
    int quantity,
    BigDecimal unitPrice,
    BigDecimal lineTotal
) {}

public record OrderDetailView(
    Long orderId,
    String customerName,
    BigDecimal total,
    List<OrderLineView> lines
) {}
~~~

~~~java
@Transactional(readOnly = true)
public OrderDetailView getDetail(Long orderId) {
    PurchaseOrder order = orders.findDetailById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));

    List<OrderLineView> lines = order.getItems().stream()
        .map(item -> new OrderLineView(
            item.getId(),
            item.getProduct().getSku(),
            item.getProduct().getName(),
            item.getQuantity(),
            item.getUnitPrice(),
            item.getLineTotal()
        ))
        .toList();

    return new OrderDetailView(
        order.getId(),
        order.getCustomer().getFullName(),
        order.getTotal(),
        lines
    );
}
~~~

Place the two records in an appropriate package and import BigDecimal/List; `getDetail` is an **additional method in OrderApplicationService**. Do not return the entity graph directly to JSON as that easily causes lazy loading, reference cycles, and unnecessary data exposure.

### 15.2. Finding which orders contain a product

~~~java
@Query("""
    select distinct i.order
    from OrderItem i
    where i.product.sku = :sku
    """)
List<PurchaseOrder> findOrdersContainingSku(@Param("sku") String sku);
~~~

The query starts from **OrderItem** because the link itself holds the Product. If additional filters on quantity, locked price, or return status are needed, simply extend the conditions on OrderItem instead of wrestling with a hidden ManyToMany collection.

### 15.3. Quantity and revenue statistics

~~~java
@Query("""
    select sum(i.quantity)
    from OrderItem i
    where i.product.id = :productId
      and i.order.status = :status
    """)
Long sumSoldQuantity(@Param("productId") Long productId,
                     @Param("status") OrderStatus status);
~~~

~~~java
@Query("""
    select sum(i.quantity * i.unitPrice)
    from OrderItem i
    where i.order.status = :status
    """)
BigDecimal sumOrderValue(@Param("status") OrderStatus status);
~~~

SQL aggregates can return null when no rows match; the service should normalize null to 0 if appropriate for the domain. In this example “revenue” is only treated as the sum of line values for CONFIRMED orders, excluding refunds, fees, discounts, or taxes.

### 15.4. Why be careful with pagination?

One PurchaseOrder has many OrderItems, so joining produces **multiple SQL rows for the same order**. Do not combine collection **JOIN FETCH** directly with `Pageable` assuming DB `LIMIT/OFFSET` still represents the right number of orders. Hibernate may have to paginate in memory or reject the query depending on configuration.

For list screens, prefer projections/DTOs fetching only order and customer columns; if items for a page must also be loaded, query in two steps: paginate order IDs first, then fetch details for that set of IDs while preserving page order.

## 16. Lazy loading, N+1, and access direction

**@ManyToOne** defaults to eager in JPA; in the entities above, we explicitly set **fetch = LAZY** on OrderItem to Order/Product and PurchaseOrder to Customer. **@OneToMany** is usually lazy. When code calls **order.getItems()**, Hibernate may query to load the collection; when calling **item.getProduct().getName()**, another SELECT may occur.

N+1 example:

~~~java
List<PurchaseOrder> orders = findRecentOrders();
for (PurchaseOrder order : orders) {
    System.out.println(order.getItems().size());
}
~~~

If each collection loads individually, the system may run one query fetching the list plus many queries fetching items. Over a large list of orders, this cost grows rapidly.

Approaches:

- **Single-order detail:** fetch-join the needed relationships or use a DTO query.
- **Paginated list:** projection for displayed columns; load items via batch or a separate query for the page's order IDs.
- **Reports:** aggregate JPQL/SQL over OrderItem instead of loading thousands of entities and computing in Java.
- **Observe:** enable SQL logging and measure statement counts before picking an optimization strategy.

Do not turn all relationships into **EAGER**, as simple use cases will pull unnecessary data. With **spring.jpa.open-in-view=false**, construct DTOs inside service transactions to avoid accessing lazy collections after the persistence context closes.

## 17. Concurrent updates and link-specific business rules

Precisely because an OrderItem has quantity, locked price, and status, there must be a concurrency policy rather than treating it as just an element in a List.

### 17.1. Two requests editing quantity concurrently

Suppose OrderItem has quantity = 1. Request A changes it to 2, while Request B changes it to 3 based on the same stale data. Without concurrency checks, the last write can overwrite the first.

You can add:

~~~java
@Version
private long version;
~~~

to OrderItem if you want optimistic locking **per line**. When Hibernate updates a versioned entity, the statement checks the old version, for example:

~~~sql
UPDATE order_items
SET quantity = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If no row is updated because version has changed, Hibernate raises an optimistic-lock conflict. The caller must handle it by reloading, reporting a conflict, or retrying **the whole transaction** per policy. **@Version on PurchaseOrder** in the example can protect certain aggregate changes, but do not assume it detects every direct modification to an OrderItem field if OrderItem lacks a version; define the concurrency boundary you need to guard.

### 17.2. Two orders buying the last item in stock

Suppose 1 unit remains in stock, and two different orders are confirmed concurrently. This is contention on **Product.stockQuantity**, not just OrderItem. It requires transactions and a locking strategy or conditional DB update.

An illustrative approach is locking the Products during confirmation:

~~~java
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select p from Product p where p.id = :id")
Optional<Product> findByIdForUpdate(@Param("id") Long id);
~~~

Place this method in **ProductRepository**. Likewise, lock the order when changing status:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select o from PurchaseOrder o where o.id = :id")
Optional<PurchaseOrder> findByIdForUpdate(@Param("id") Long id);
~~~

Place the second method in **PurchaseOrderRepository**. In the service:

~~~java
@Transactional
public void confirmOrder(Long orderId) {
    PurchaseOrder order = orders.findByIdForUpdate(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));

    if (order.getStatus() != OrderStatus.DRAFT) {
        throw new IllegalStateException("Order has already been processed");
    }

    var lines = order.getItems().stream()
        .sorted(java.util.Comparator.comparing(
            line -> line.getProduct().getId()))
        .toList();

    for (OrderItem item : lines) {
        Product product = products.findByIdForUpdate(
            item.getProduct().getId())
            .orElseThrow(() ->
                new IllegalArgumentException("Product does not exist"));
        product.decreaseStock(item.getQuantity());
    }

    order.confirm();
    // Dirty checking writes changes at flush/commit.
}
~~~

Locking **PurchaseOrder** prevents confirming the same order twice along this service path. Locking **Products** in ascending ID order reduces deadlock risk when multiple orders contain overlapping products. If stock is insufficient on any line, the runtime exception rolls back changes in the transaction.

This is **one sample strategy**, not the only solution: optimistic locking on Product, atomic SQL **UPDATE ... SET stock_quantity = stock_quantity - ? WHERE stock_quantity >= ?**, or a reservation model may fit better at different scales. Lock behavior, isolation, and deadlocks must be tested on the real target DB; H2 does not fully represent PostgreSQL/MySQL.

### 17.3. Do not change link identity to “fix” business data

A request to change `productId` on an OrderItem after confirmation can corrupt historical records. For exchanges, returns, or product replacements, model them as explicit actions with their own audit trail. Changing a foreign key is not necessarily equivalent to editing a regular field.

## 18. Another application: Membership with role and expiration

Consider **User** and **Team** entities. A person can belong to many teams; a team has many members. Using only:

~~~java
@ManyToMany
private Set<User> members;
~~~

cannot directly manage per-team roles or membership expiration dates. Create an entity:

~~~java
@Entity
@Table(
    name = "team_memberships",
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"team_id", "user_id"}
    )
)
public class Membership {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "team_id", nullable = false)
    private Team team;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "user_id", nullable = false)
    private User user;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private MembershipRole role;

    @Column(name = "joined_at", nullable = false)
    private Instant joinedAt;

    @Column(name = "expires_at")
    private Instant expiresAt;

    protected Membership() {}

    public boolean isActiveAt(Instant time) {
        return joinedAt.compareTo(time) <= 0
            && (expiresAt == null || time.isBefore(expiresAt));
    }
}
~~~

This is skeleton code: define **Team**, **User**, **MembershipRole**, Java/JPA imports, and appropriate business constructors before placing it in a full project. The main point is that Membership becomes the place to check **what permissions a member has**, **whether they have joined**, and **at what time it is active**.

With repeated join/leave history, unique `(team_id, user_id)` **is no longer suitable** if multiple records over time are allowed. You can switch to an auto-generated ID per stint and add an “at most one active membership” constraint using a partial unique index (if supported by the database), or record stints in a separate history table.

Thus **the business rules of the link must dictate keys and constraints**, not the other way around.

## 19. API and DTOs: protecting the association entity from arbitrary edits

A practical API can be structured as:

| Action | Business meaning |
|---|---|
| POST /orders | Create draft order with list of productId and quantity |
| GET /orders/{id} | Return DTO containing lines, locked prices, and total |
| PATCH /orders/{id}/items/{itemId} | Change quantity if order is still draft |
| DELETE /orders/{id}/items/{itemId} | Remove line from draft order |
| POST /orders/{id}/confirm | Check stock and confirm once |

Do not accept an entire OrderItem entity from JSON and **merge** it directly. Clients must not arbitrarily specify:

- someone else's orderId,
- productId to alter a historical link,
- locked unitPrice or discount when disallowed,
- a status bypassing the order workflow.

Example request DTO:

~~~java
public record ChangeQuantityRequest(int quantity) {}
~~~

The service fetches the managed entity by verified orderId/itemId and calls **changeQuantity()**. For deletion, use the **removeItem()** business method rather than letting clients delete parts of the graph by submitting a list missing elements.

For list-update requests, clearly define:

1. **Full replace:** elements absent from the payload are deleted or unlinked.
2. **Partial patch:** absent elements remain intact; only specified items change.

Without distinguishing these, **clear() then addAll()** code can delete/re-insert batches of rows, losing history or violating constraints. An association entity with its own ID supports diffing by itemId and keeping unchanged lines intact.

## 20. Migrating from @ManyToMany to an association entity

A running system may start with a join table containing only **(order_id, product_id)** and later gain requirements for quantity and unitPrice. The transition requires a data migration, not just changing annotations.

Example process:

1. **Add new structure**: create the `order_items` table with id, two FKs, quantity, unit_price, and unique constraint.
2. **Backfill** each old link into an OrderItem. Determine a valid default quantity (e.g., 1) and **the source of historical prices**. If purchase-time prices were not recorded previously, they cannot be accurately recovered from Product's current price alone; mark/reconcile from another source instead of fabricating data.
3. **Dual-read / reconcile** link counts and query results between old and new structures during the transition if needed.
4. **Switch the application write path** to OrderItem; add a final sync/backfill mechanism if the system remains under live traffic during cutover.
5. **Drop old mappings and the old join table** only after verifying data and confirming all callers use the new model.

In PostgreSQL, an illustrative backfill:

~~~sql
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT op.order_id,
       op.product_id,
       1,
       p.current_price
FROM order_products op
JOIN products p ON p.id = op.product_id;
~~~

**Only use this form if the business has grounds to accept quantity = 1 and current_price as the conversion-time price.** For historical invoices, using current_price is very likely wrong; obtain locked prices from transaction records or manual reconciliation. Before running on real data, also consider duplicates, NULLs, foreign keys, table size, locking, and migration rollback.

In production, Hibernate **ddl-auto=update** is not a safe data migration strategy. Use Flyway/Liquibase and let Hibernate validate mappings when appropriate (**ddl-auto=validate**).

## 21. Testing the association entity against a real database

The most valuable tests are **integration tests** on the same DB type as deployment (e.g., PostgreSQL via Testcontainers) to prove cascades, constraints, lazy loading, and transactions.

### 21.1. Scenarios to prove

| Scenario | Expected outcome |
|---|---|
| New order with two products | 1 PurchaseOrder and 2 OrderItems; locked prices right, total right |
| Single request with duplicate productId | Service rejects or merges per chosen rule; this example rejects |
| Two requests trying to create duplicate lines in same order | DB unique constraint rejects duplicate state |
| Changing Product.currentPrice after ordering | Price on existing OrderItem and order total remain unchanged |
| Updating quantity on draft order | One row UPDATEd, total changes accordingly |
| Editing/deleting line on confirmed order | Business method rejects |
| Deleting an OrderItem via orphanRemoval | OrderItem disappears; Product still exists |
| One line fails midway in createDraft | Entire transaction rolls back cleanly |
| Loading order details | Complete DTO independent of closed persistence context |
| Two orders racing for last item in stock | Cannot oversell stock |
| Two requests confirming same order | Stock is not deducted twice |

### 21.2. Sample test: price snapshot and link lifecycle

~~~java
@SpringBootTest
class OrderItemIntegrationTest {
    @Autowired EntityManager em;
    @Autowired OrderApplicationService orderService;

    @Test
    void keepsHistoricalPriceAfterProductPriceChanges() {
        // Arrange: use a separate fixture transaction to create Customer, Product,
        // then call createDraft with valid productId.
        // Act: change Product.currentPrice in another transaction.
        // Assert: OrderItem.unitPrice and OrderDetailView total do not change.
    }

    @Test
    void removingLineDoesNotDeleteProduct() {
        // Arrange: create a draft order with one OrderItem.
        // Act: call removeLine(orderId, itemId), commit transaction.
        // Assert: OrderItem is deleted, Product still exists.
    }
}
~~~

This is a skeleton guiding the tests; add imports and fixture/test transaction setup before running. Asserting solely on in-memory collections is insufficient: **flush/commit, clear the persistence context, and re-query the DB** to prove the real data changed.

### 21.3. Observing SQL from Hibernate

With Spring Boot/Hibernate 6, in a local environment:

~~~yaml
spring:
  jpa:
    open-in-view: false
    show-sql: false
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Observe the SQL:

- Create order: INSERT order and OrderItems, **do NOT re-INSERT Product**.
- Edit quantity: UPDATE only the changed row.
- Delete line: DELETE OrderItem, do NOT DELETE Product.
- Fetch one order: inspect joins and SQL row count.

Bind logging at TRACE level may log sensitive data, so only enable it when diagnosing in suitable environments. SQL logs are the source of truth for emitted DML; do not infer solely from how many times **save()** is called.

## 22. Common pitfalls when modeling association entities

| Symptom | Possible cause | Fix |
|---|---|---|
| Want to add quantity while keeping @ManyToMany | Join table is hidden behind Product collection | Create association entity holding quantity and two @ManyToOnes |
| Same product appears on multiple lines in one order | Missing duplicate check or unique constraint | Add UNIQUE(order_id, product_id) if required by business |
| Old invoice price changes when catalog price changes | Computing total from Product.currentPrice | Store unitPrice snapshot on OrderItem |
| Adding item to List writes null order_id FK | Mutated only mappedBy side without setting owning side | Helper method sets OrderItem.order |
| Removing item from List leaves item in DB | Missing orphanRemoval or owning side not updated | Choose proper child lifecycle and design remove method |
| Deleting line deletes Product | Misdirected Cascade REMOVE/ALL from link to independent entity | Do not cascade delete Product |
| Merging request DTO loses locked price/association | Merging detached graph with null/missing fields | Load managed entity and invoke selective business methods |
| Set fails to remove item after persist | equals/hashCode depends on unstable ID | Design consistent identity or use List/lookup by ID |
| Order list query runs too many SQL statements | Lazy N+1 on items or product | Appropriate projection, fetch plan/batch, and SQL measurement |
| Collection JOIN FETCH with pagination is wrong/slow | Join multiplies parent rows | Paginate IDs/projection first, fetch details afterward |
| Association entity not saved after create | Missing cascade persist or explicit persist | Check lifecycle, owning side, transaction, and SQL |
| Concurrent quantity edits overwrite each other | Missing optimistic/pessimistic concurrency policy | @Version on appropriate entity or lock/use-case checks |
| Cannot record multiple enrollment stints | Key/unique restricts to single user–course pair | Design per-stint identity, adjust constraints |
| Hibernate schema differs from production | Changed annotations without migration | Versioned migrations and testing on real database |

## 23. Capstone practice exercise

Build a small application with the following steps, focusing on the lifecycle and SQL of the association entity:

1. Create a Customer, two Products, and a draft PurchaseOrder.
2. Add two OrderItems: keyboard quantity 2 at locked price 250,000; mouse quantity 1 at locked price 120,000. Verify total **620,000**.
3. Increase keyboard price to 300,000 and read the old order. Explain why the total remains **620,000**.
4. Update keyboard quantity in the draft order to 3, inspect SQL logs, and compute the new total **870,000** (3 × 250,000 + 120,000).
5. Try adding keyboard a second time: the service must reject it, and the database must have a unique constraint.
6. Remove the mouse line: verify DELETE on order_items and confirm the mouse Product still exists.
7. Confirm the order: lock required data, deduct stock by quantity, change status. Try confirming again and editing a line after confirmation; both must be rejected.
8. Trigger two concurrent requests buying a product with stock 1; verify that both orders cannot succeed concurrently.
9. Write JPQL to find orders containing a SKU, aggregate sold quantity, and total line value; compare SQL counts against iterating entities in Java.
10. Re-implement with a composite key in an experimental version using **@EmbeddedId + @MapsId**, analyzing what changes in APIs, unique constraints, and persist order.

A complete solution must explain **why OrderItem has its own identity/attributes/rules**, which foreign key owns the link, when Hibernate INSERTs/UPDATEs/DELETEs OrderItem, and why Product/Customer remain independent.

## 24. Principles to carry into other domains

When encountering multi-valued associations, ask:

1. **Does the relationship have attributes?** If you need quantity, role, enrolledAt, effectiveFrom, grade, status, or unitPrice, an association entity is usually a good choice.
2. **Does the relationship have its own rules?** If it has status transitions, edits, renewals, refunds, or auditing, express them via business methods on the association entity or owning aggregate.
3. **What is the identity of a link?** Is the FK pair truly unique across all time or can the relationship have multiple stints/historical segments? Choose a surrogate ID or composite ID accordingly.
4. **If the link is removed, which entity must remain alive?** Clearly separate deleting an association from deleting a shared entity. Cascade and orphanRemoval must reflect the business lifecycle.
5. **Which values must be locked per transaction?** Never re-read current prices or rules to compute historical data when business rules require immutability.
6. **Who is allowed to make changes?** Place transactions and validation in use cases, use helper methods synchronizing both sides, and let DB constraints guard races across concurrent transactions.
7. **How much data does this query need?** Association entities offer strong query/projection capabilities, yet still require controlling LAZY, N+1, and pagination.

**A join table becomes an association entity when the relationship itself carries business meaning.** Replacing `@ManyToMany` with OrderItem, Enrollment, or Membership clarifies the data to store, rules to enforce, and lifecycles to manage. Hibernate maps that model to a relational database; correctness still depends on aggregate design, keys/constraints, transactions, and how the application uses its entities.
