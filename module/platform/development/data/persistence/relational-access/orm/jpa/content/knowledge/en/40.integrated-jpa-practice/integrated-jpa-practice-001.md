# Designing the Customer, Order, Order Item, and Product Model

> **Module:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Integrated Practice  
> **Problem Statement:** Designing the Customer, Order, Order Item, and Product Model

A sales system has four core objects: **customer** (*Customer*), **order** (*Order*), **order item** (*OrderItem/OrderLine*), and **product** (*Product*). Looking only at the UI, one might think an order is simply a list of products. However, when designing with Jakarta Persistence (JPA), several additional important questions must be answered:

- Which customer owns the order?
- How does a product appear across multiple orders?
- Do quantity and unit price belong to the product or to the order item?
- Why should an order and a product not be mapped directly using `@ManyToMany`?
- If the product's price and name change later, will transaction history be altered?
- Should deleting an order item delete the product?
- What transaction and locking strategy is needed when two customers buy the last remaining unit of a product at the same time?
- How can we query order lists, order details, and totals without encountering N+1 queries or broken pagination?
- Which invariants belong to the domain, which constraints belong to the DB, and which behaviors require actual testing?

This practice builds an end-to-end model: business requirements → ERD → entities/value objects → JPA mappings → SQL schema → use-case service → repository/read model → transaction/concurrency → testing. The goal is not merely to make `em.persist()` run, but to **keep transactional data accurate over time**.

The examples use `jakarta.persistence.*`, Java `BigDecimal`, JUnit 5, and Spring `@Transactional`; DDL examples are illustrated in PostgreSQL. Policies for tax, promotions, refunds, shipping, and multiple warehouses are left for extensions. The snippets can be split into corresponding Java files in a project.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Translate sales requirements into four entities with clear responsibilities.
2. Draw an ERD and mark 1:N/N:1 cardinalities.
3. Understand why `OrderItem` is a separate entity rather than just an anonymous join table.
4. Distinguish technical primary keys from business keys such as SKU and orderNumber.
5. Identify the owning side, inverse side, and `mappedBy` in JPA.
6. Decide on cascade and orphanRemoval according to the business lifecycle.
7. Avoid cascading REMOVE to shared Customer or Product entities.
8. Use Money/BigDecimal instead of double for selling prices.
9. Store snapshots of price, SKU, and product name on OrderItem.
10. Build domain invariants for quantity, currency, duplicate products, and order status.
11. Distinguish the CustomerOrder aggregate root from the Product catalog.
12. Create `@ManyToOne`, `@OneToMany`, `@Embedded`, and `@Version` mappings with proper roles.
13. Write SQL migrations including primary keys, foreign keys, UNIQUE, CHECK, and indexes.
14. Use transactions for creating and placing orders.
15. Understand optimistic locking, concurrency, and the oversell problem.
16. Recognize the limitation of `@Version` on the root when only child collections are modified.
17. Design APIs/repositories to read order lists using DTOs.
18. Avoid N+1 queries and incorrect collection-fetch pagination.
19. Know why Product/Customer should be deactivated rather than deleting history.
20. Test domain logic without a DB and test mappings with `flush/clear/find`.
21. Test inventory under two competing transactions.
22. Explain design choices and future extension directions.

---

## 2. Business Requirements of the Practice

Suppose the system sells books and accessories:

1. A customer has an ID, a unique email, a name, and an active status.
2. A product has an ID, a unique SKU, a name, a current price, a stock quantity, and an active status.
3. A customer can create multiple orders.
4. Each order belongs to exactly one customer.
5. A new order starts in the `DRAFT` status and may temporarily be empty.
6. An order has multiple order items; each item belongs to exactly one order.
7. An order item references exactly one product and has a quantity greater than 0.
8. A product can appear in multiple orders.
9. In this version of the practice, a product has only **one line per order**; to buy more, change the quantity.
10. When adding a product to an order, the line stores the price, SKU, and name at the time of addition.
11. An order that is already `PLACED` must not have its items/quantities/prices silently modified.
12. An empty order cannot be placed.
13. When placing an order, stock is deducted; it must never become negative.
14. If one product lacks stock, partial changes to the order must not be committed.
15. A deactivated customer cannot create new orders.
16. A discontinued product cannot be added to new orders.
17. Order history must remain readable after the catalog or profile changes.

### 2.1. Unresolved Scope

This lesson does not yet implement taxes, discounts, shippers, payment gateways, refunds, multi-warehouse inventory, checkout-time pricing, shipping addresses, or personal data erasure under specific policies. These are additional use cases and should not be silently guessed and crammed into a single `Order` entity.

### 2.2. Rules Must Be Written Before Annotations

If you do not yet know whether an order allows multiple lines for the same product, adding UNIQUE(order_id,product_id) can be wrong from the start. If you have not decided whether the price is locked at add-to-cart time or at checkout time, you cannot design a complete item price snapshot.

---

## 3. ERD Diagram

```text
+--------------------+
|      customers     |
+--------------------+
| PK id              |
| UQ email           |
| display_name       |
| active             |
| version            |
+----------+---------+
           |
           | 1
           | N
+----------v---------+
|   customer_orders  |
+--------------------+
| PK id              |
| UQ order_number    |
| FK customer_id     |
| status             |
| created_at         |
| placed_at          |
| version            |
+----------+---------+
           |
           | 1
           | N
+----------v---------+         +---------------------+
|     order_items    |   N:1   |       products      |
+--------------------+-------->+---------------------+
| PK id              |         | PK id               |
| FK order_id        |         | UQ sku              |
| FK product_id      |         | name                |
| line_number        |         | price_amount        |
| quantity           |         | price_currency      |
| unit_amount        |         | stock_quantity      |
| unit_currency      |         | active              |
| sku_snapshot       |         | version             |
| name_snapshot      |         +---------------------+
+--------------------+

UNIQUE(order_id, product_id)
UNIQUE(order_id, line_number)
```

### 3.1. Cardinality

| Relationship | Meaning | FK |
|---|---|---|
| Customer 1:N CustomerOrder | One customer has many orders; each order belongs to one customer | customer_orders.customer_id |
| CustomerOrder 1:N OrderItem | One order has many lines; each line belongs to one order | order_items.order_id |
| Product 1:N OrderItem | One product appears in many lines across many orders | order_items.product_id |

### 3.2. Why the Order–Product Relationship Looks Like N:N

From a business perspective, many Orders contain many Products. However, the link carries **quantity, unitPrice, snapshot, and lineNumber**, so an intermediate entity `OrderItem` is required.

### 3.3. Why Choose customer_orders Instead of order?

`ORDER` is a common SQL keyword; naming the table `customer_orders` avoids quoting identifiers and reduces portability risks.

---

## 4. Why Not Use @ManyToMany Directly?

An initial mapping:

```java
@ManyToMany
private Set<Product> products = new HashSet<>();
```

only represents which Products an Order has. It cannot express:

- How many units are purchased?
- What was the unit price at the time of purchase?
- What is the display line order?
- What were the name/SKU on the old invoice?
- Are there different discounts/taxes/warehouses per line?

Therefore, you should design it as:

```text
CustomerOrder --< OrderItem >-- Product
```

### 4.1. OrderItem Is an Association Entity

It has its own ID/lifecycle and data. `order_id` and `product_id` identify the relationship; `quantity` and `unitPrice` define the transaction.

### 4.2. Composite Key or Surrogate Key?

You can use `@EmbeddedId(orderId,productId)` if a product is unique per order. This lesson chooses a separate `OrderItem.id Long` and DB UNIQUE(order_id,product_id). This keeps referencing and changing policies later simpler.

### 4.3. If Two Lines for the Same Product Are Allowed Later

For example, the same SKU fulfilled from two warehouses or with different discounts: you must change both the domain duplicate policy and the UNIQUE constraint. Do not just remove Java validation and forget the migration.

---

## 5. Identifying the Aggregate Root and Lifecycle

```text
Customer --------------------.
  independent                |
                             v
                        CustomerOrder
                        aggregate root
                             |
                       owns lifecycle
                             |
                             v
                          OrderItem
                             |
                        references
                             |
                             v
                          Product
                         independent
```

### 5.1. Customer and Product Exist Independently

Deleting an OrderItem must not delete the Product. Deleting an Order must not delete the Customer. Do not put cascade REMOVE on these two references.

### 5.2. OrderItem Depends on Order

An order item has no meaning outside an Order in this model. `CascadeType.ALL` and `orphanRemoval=true` on `CustomerOrder.items` are appropriate when modifications only go through aggregate methods.

### 5.3. Domain Ownership Differs from Association Owning Side

The JPA owning side is the side that writes the foreign key; in OrderItem, the `order`/`product` fields with `@ManyToOne` hold the FKs. Business lifecycle ownership, however, belongs to CustomerOrder, not Product.

### 5.4. An Aggregate Does Not Replace a Transaction

It protects internal invariants, whereas updating Product stock and transitioning Order status must be coordinated by a transaction.

---

## 6. Primary Keys, Business Keys, and Deletion States

| Entity | PK | Business key | Notes |
|---|---|---|---|
| Customer | Long IDENTITY | normalized email | Email can change |
| Product | Long IDENTITY | SKU | Stable catalog reference |
| CustomerOrder | Long IDENTITY | orderNumber | Used for reconciliation/idempotency |
| OrderItem | Long IDENTITY | orderId+productId per policy | UNIQUE in DB |

### 6.1. Do Not Use Email as the PK

Changing an email becomes painful when thousands of Orders reference it. A surrogate ID is less volatile.

### 6.2. Do Not Hard-Code ID=1 in Tests

Sequence/IDENTITY does not guarantee contiguous values, especially when transactions roll back or tests run in parallel.

### 6.3. Customer/Product Should Be Deactivated

Preserve foreign keys and order history. `active=false` forbids new transactions under domain policy without deleting old transactions. The right to erase/anonymize PII requires a separate policy.

### 6.4. Idempotency Is Not Just UNIQUE

`UNIQUE(order_number)` protects against duplicate codes, but the order-creation API must also define the response when a request with the same idempotency key is resent after a timeout; do not create another order just because the client retried.

---

## 7. Value Object Money and BigDecimal

Do not use `double` as an exact monetary source. A Money object consists of amount and currency.

```java
package demo.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Locale;
import java.util.Objects;

@Embeddable
public class Money {

    @Column(name = "amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(name = "currency", nullable = false,
            length = 3)
    private String currency;

    protected Money() {}

    public Money(BigDecimal amount, String currency) {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Negative money not allowed");
        }

        String code =
            currency.trim().toUpperCase(Locale.ROOT);

        Currency.getInstance(code);

        this.amount = amount.setScale(
            2, RoundingMode.UNNECESSARY);
        this.currency = code;
    }

    public static Money zero(String currency) {
        return new Money(BigDecimal.ZERO, currency);
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other);

        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currency mismatch");
        }

        return new Money(
            amount.add(other.amount), currency);
    }

    public Money times(int positiveQuantity) {
        if (positiveQuantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        return new Money(
            amount.multiply(
                BigDecimal.valueOf(positiveQuantity)),
            currency
        );
    }

    public BigDecimal getAmount() { return amount; }
    public String getCurrency() { return currency; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof Money other)) return false;
        return amount.equals(other.amount)
            && currency.equals(other.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount, currency);
    }
}
```

### 7.1. Scale Policy in This Lesson

The example chooses 2 decimal places; some currencies like VND or tax calculation systems require different scales/rounding. Do not apply scale=2 to every domain without business requirements.

### 7.2. Money Has Value-Based Equality

Two Money instances `10.0 USD` and `10.00 USD` normalize to the same scale of 2, so they are equal via `equals`. Entities with generated IDs have different equality/identity concerns.

### 7.3. Never Add Mismatched Currencies

`10 USD + 10 EUR` is not `20 USD`. Orders in this example require all Items to share the same currency; a multi-currency system needs explicit exchange rates and conversion snapshots.

### 7.4. JPA @Embeddable Does Not Verify the Schema by Itself

Unit testing `Money.plus` proves the arithmetic. An integration test with `persist/flush/clear/find` proves amount/currency are persisted properly.

---

## 8. Customer Entity

```java
package demo.shop.domain;

import jakarta.persistence.*;
import java.util.Locale;
import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email",
            nullable = false, unique = true, length = 254)
    private String email;

    @Column(name = "display_name",
            nullable = false, length = 150)
    private String displayName;

    @Column(name = "active", nullable = false)
    private boolean active;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Customer() {}

    public Customer(String email, String displayName) {
        Objects.requireNonNull(email);

        String normalized = email.trim()
            .toLowerCase(Locale.ROOT);

        if (normalized.isBlank()
                || !normalized.contains("@")) {
            throw new IllegalArgumentException(
                "Invalid email");
        }
        if (displayName == null
                || displayName.isBlank()) {
            throw new IllegalArgumentException(
                "Display name required");
        }

        this.email = normalized;
        this.displayName = displayName.trim();
        this.active = true;
    }

    public void deactivate() {
        active = false;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Display name required");
        }
        displayName = newName.trim();
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }
    public boolean isActive() { return active; }
    public long getVersion() { return version; }
}
```

### 8.1. Why Is `Customer.orders` Not Mandatory?

The relationship already exists via `CustomerOrder.customer`. An Orders list on Customer could pull thousands of records into the persistence context; for history pages, query/paginate from the CustomerOrder repository instead.

### 8.2. Email Validation in This Example Is Minimal

`contains("@")` is not a production email validator. A real system needs policies for Unicode, casing, normalization, and database uniqueness/collation. Do not treat this illustrative logic as a complete validation standard.

### 8.3. Deactivate Instead of Remove

Inactive customers cannot create new Orders, yet historical Orders must still be displayable. When personal data deletion obligations apply, design anonymization or separate PII from records appropriately.

---

## 9. Product Entity

```java
package demo.shop.domain;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku",
            nullable = false, unique = true, length = 80)
    private String sku;

    @Column(name = "name",
            nullable = false, length = 200)
    private String name;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(name = "price_amount",
                nullable = false, precision = 19, scale = 2)),
        @AttributeOverride(
            name = "currency",
            column = @Column(name = "price_currency",
                nullable = false, length = 3))
    })
    private Money currentPrice;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Column(name = "active", nullable = false)
    private boolean active;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Product() {}

    public Product(String sku, String name,
                   Money price, int stockQuantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU required");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "Name required");
        }
        if (stockQuantity < 0) {
            throw new IllegalArgumentException(
                "Stock cannot be negative");
        }

        this.sku = sku.trim();
        this.name = name.trim();
        this.currentPrice = Objects.requireNonNull(price);
        this.stockQuantity = stockQuantity;
        this.active = true;
    }

    public void changePrice(Money price) {
        currentPrice = Objects.requireNonNull(price);
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Name required");
        }
        name = newName.trim();
    }

    public void deactivate() {
        active = false;
    }

    public void reserveStock(int quantity) {
        if (!active) {
            throw new IllegalStateException(
                "Product is inactive");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        if (stockQuantity < quantity) {
            throw new IllegalStateException(
                "Insufficient stock");
        }

        stockQuantity -= quantity;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public Money getCurrentPrice() {
        return currentPrice;
    }
    public int getStockQuantity() {
        return stockQuantity;
    }
    public boolean isActive() { return active; }
    public long getVersion() { return version; }
}
```

### 9.1. Product Describes the Current Catalog

Price and name can change. Historical OrderItem calculations must not rely on currentPrice/name when rendering invoices.

### 9.2. Do Not Map Product.orderItems Unless Needed

Product sales history can be queried via OrderItem; avoid unnecessary large collections on Product.

### 9.3. Stock Is a Simplified Model

`stockQuantity` illustrates a product in a single warehouse, deducted when placing an order. Real systems may have InventoryItem/StockReservation/Warehouse and ledgers to handle multiple warehouses, returns, holds, or expirations.

### 9.4. @Version Is Important

If all stock modifications go through versioned JPA updates, the provider can detect stale concurrent modifications. However, ensure native SQL writers or batch jobs do not bypass the versioning contract.

---

## 10. Order Status Enum

```java
package demo.shop.domain;

public enum OrderStatus {
    DRAFT,
    PLACED
}
```

```text
     create
       |
       v
     DRAFT
       |  add/change/remove items
       |
       |  place, validate, reserve stock
       v
     PLACED
       |  immutable item history
       v
  future flows: shipment/payment/cancel
```

### 10.1. DRAFT Can Be Empty, PLACED Cannot Be Empty

That is a domain invariant. A CHECK constraint on a single Order row cannot easily count child rows; appropriate domain/service/transaction rules and tests are needed.

### 10.2. Why Not Add CANCELLED Yet?

Cancelling a placed order may require restocking inventory, cancelling payments, and cancelling shipments. Adding an enum value without defining transitions/compensation easily corrupts data.

### 10.3. EnumType.STRING

Storing `"DRAFT"` and `"PLACED"` instead of ordinals makes inspecting history and migrations easier, though renaming an enum value still requires data migration.

---

## 11. OrderItem Entity

```java
package demo.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(
    name = "order_items",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_item_product",
            columnNames = {"order_id", "product_id"}),
        @UniqueConstraint(
            name = "uq_item_line",
            columnNames = {"order_id", "line_number"})
    }
)
public class OrderItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private CustomerOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "line_number", nullable = false)
    private int lineNumber;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "sku_snapshot",
            nullable = false, length = 80)
    private String skuSnapshot;

    @Column(name = "name_snapshot",
            nullable = false, length = 200)
    private String nameSnapshot;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(name = "unit_amount",
                nullable = false, precision = 19, scale = 2)),
        @AttributeOverride(
            name = "currency",
            column = @Column(name = "unit_currency",
                nullable = false, length = 3))
    })
    private Money unitPrice;

    protected OrderItem() {}

    OrderItem(CustomerOrder order, Product product,
              int lineNumber, int quantity) {
        if (order == null || product == null) {
            throw new IllegalArgumentException(
                "Order/product required");
        }
        if (lineNumber <= 0 || quantity <= 0) {
            throw new IllegalArgumentException(
                "Line number and quantity must be positive");
        }
        if (!product.isActive()) {
            throw new IllegalStateException(
                "Product unavailable");
        }

        this.order = order;
        this.product = product;
        this.lineNumber = lineNumber;
        this.quantity = quantity;
        this.skuSnapshot = product.getSku();
        this.nameSnapshot = product.getName();
        this.unitPrice = product.getCurrentPrice();
    }

    void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        quantity = newQuantity;
    }

    void unlinkFromOrder() {
        order = null;
    }

    public Money lineTotal() {
        return unitPrice.times(quantity);
    }

    public Long getId() { return id; }
    public CustomerOrder getOrder() { return order; }
    public Product getProduct() { return product; }
    public int getLineNumber() { return lineNumber; }
    public int getQuantity() { return quantity; }
    public String getSkuSnapshot() {
        return skuSnapshot;
    }
    public String getNameSnapshot() {
        return nameSnapshot;
    }
    public Money getUnitPrice() { return unitPrice; }
}
```

### 11.1. Capturing Transaction Data

`unitPrice`, `skuSnapshot`, and `nameSnapshot` are stored on OrderItem when the line is created. A new Product price/name does not modify the snapshot fields.

### 11.2. Product Has No Cascade

`OrderItem.product` is a shared reference. Do not place `CascadeType.ALL` or `REMOVE` on `@ManyToOne Product`.

### 11.3. Which Side Writes the FK?

`OrderItem.order` and `OrderItem.product` with `@JoinColumn` are the owning sides of the two associations.

### 11.4. Why Have lineNumber?

So the order has a stable line sequence determined by the domain. UNIQUE(order_id,line_number) protects the state at the DB level; `@OrderBy("lineNumber ASC")` on the parent helps read items in the right order.

### 11.5. No Setter to Change Price After Creation

If repricing in DRAFT is desired, design a domain method with a clear policy. Do not let controllers arbitrarily modify OrderItem.unitPrice, especially after PLACED.

---

## 12. CustomerOrder Entity

```java
package demo.shop.domain;

import jakarta.persistence.*;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "customer_orders")
public class CustomerOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number",
            nullable = false, unique = true, length = 80)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "placed_at")
    private Instant placedAt;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true)
    @OrderBy("lineNumber ASC")
    private List<OrderItem> items =
        new ArrayList<>();

    protected CustomerOrder() {}

    public CustomerOrder(
            String orderNumber,
            Customer customer,
            Instant createdAt) {

        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException(
                "Order number required");
        }

        this.customer =
            Objects.requireNonNull(customer);

        if (!customer.isActive()) {
            throw new IllegalStateException(
                "Inactive customer cannot create order");
        }

        this.orderNumber = orderNumber.trim();
        this.createdAt =
            Objects.requireNonNull(createdAt);
        this.status = OrderStatus.DRAFT;
    }

    public OrderItem addItem(
            Product product, int quantity) {

        requireDraft();
        Objects.requireNonNull(product);

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        if (!items.isEmpty()
            && !items.get(0).getUnitPrice()
                .getCurrency()
                .equals(product.getCurrentPrice()
                    .getCurrency())) {
            throw new IllegalArgumentException(
                "Mixed currencies are not allowed");
        }

        for (OrderItem existing : items) {
            Product previous = existing.getProduct();

            if (previous == product
                || (previous.getId() != null
                    && previous.getId().equals(
                        product.getId()))) {
                throw new IllegalArgumentException(
                    "Product already in order");
            }
        }

        int next = items.stream()
            .mapToInt(OrderItem::getLineNumber)
            .max()
            .orElse(0) + 1;

        OrderItem item =
            new OrderItem(this, product, next, quantity);

        items.add(item);
        return item;
    }

    public void changeQuantity(
            OrderItem item, int quantity) {
        requireDraft();
        requireOwned(item);
        item.changeQuantity(quantity);
    }

    public void removeItem(OrderItem item) {
        requireDraft();
        requireOwned(item);
        items.remove(item);
        item.unlinkFromOrder();
    }

    public void assertReadyToPlace() {
        requireDraft();
        if (items.isEmpty()) {
            throw new IllegalStateException(
                "Cannot place empty order");
        }
    }

    public void place(Instant now) {
        assertReadyToPlace();
        placedAt = Objects.requireNonNull(now);
        status = OrderStatus.PLACED;
    }

    public Money total() {
        if (items.isEmpty()) {
            throw new IllegalStateException(
                "Empty order has no currency");
        }

        String currency =
            items.get(0).getUnitPrice().getCurrency();

        Money sum = Money.zero(currency);
        for (OrderItem item : items) {
            sum = sum.plus(item.lineTotal());
        }
        return sum;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only DRAFT orders may change");
        }
    }

    private void requireOwned(OrderItem item) {
        if (item == null || !items.contains(item)) {
            throw new IllegalArgumentException(
                "Item not in this order");
        }
    }

    public Long getId() { return id; }
    public String getOrderNumber() {
        return orderNumber;
    }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getPlacedAt() { return placedAt; }
    public long getVersion() { return version; }
    public List<OrderItem> getItems() {
        return Collections.unmodifiableList(items);
    }
}
```

### 12.1. Why Do Item Operations Go Through Order?

To check DRAFT status, duplicate Products, currency, and owned-child rules in one place. Do not let callers mutate the collection directly.

### 12.2. Why Calculate Line Numbers Using max+1?

If line 2 is deleted, `items.size()+1` could reuse number 2 when line 3 already exists and violate UNIQUE(order_id,line_number). Max+1 avoids some collisions. If reordering is needed, add a dedicated domain operation.

### 12.3. @OrderBy vs. @OrderColumn

`@OrderBy("lineNumber ASC")` sorts by an OrderItem attribute; `@OrderColumn` persists a list index column. Do not treat them as equivalent.

### 12.4. DRAFT Can Be Empty

Suitable for an active shopping cart being edited. However, an order cannot be placed with an empty list.

### 12.5. total() Is Based on Snapshots

Do not read Product.currentPrice when calculating historical totals.

### 12.6. Note on Domain Methods in a JPA Model

An `@Entity` class has regular Java behavior; unit tests can invoke its methods without booting a provider. Separate integration tests prove mapping/cascade correctness.

---

## 13. Owning Side and Cascade Table

| Association | Mapping | FK Owning Side | Lifecycle |
|---|---|---|---|
| Order → Customer | ManyToOne + customer_id | CustomerOrder | Do not cascade Customer |
| Item → Order | ManyToOne + order_id | OrderItem | Order manages Item |
| Order → Items | OneToMany(mappedBy="order") | Inverse | Cascade ALL + orphanRemoval |
| Item → Product | ManyToOne + product_id | OrderItem | Do not cascade Product |

### 13.1. Bidirectional Synchronization

When `addItem()` creates a child, the constructor sets `item.order=this`, and the parent adds it to the List. When removing, the parent removes it from the List and the child unlinks. This pattern prevents the in-memory graph from diverging from the FK owning side.

### 13.2. Cascade Is Not ON DELETE CASCADE

JPA cascade is entity lifecycle behavior; database FK ON DELETE CASCADE is SQL engine behavior. They do not replace each other and can lead to different effects if configured unintentionally.

### 13.3. Do Not Arbitrarily Delete Historical Orders

Having `CascadeType.ALL` for Items does not mean the service should allow `em.remove(order)` in every state. Domain retention and audit policies must be checked first.

---

## 14. PostgreSQL Schema and Migration

Example of a versioned migration:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY
       PRIMARY KEY,
    email VARCHAR(254) NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_customers_email UNIQUE(email)
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY
       PRIMARY KEY,
    sku VARCHAR(80) NOT NULL,
    name VARCHAR(200) NOT NULL,
    price_amount NUMERIC(19,2) NOT NULL,
    price_currency VARCHAR(3) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_products_sku UNIQUE(sku),
    CONSTRAINT ck_products_price
       CHECK (price_amount >= 0),
    CONSTRAINT ck_products_stock
       CHECK (stock_quantity >= 0)
);

CREATE TABLE customer_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY
       PRIMARY KEY,
    order_number VARCHAR(80) NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP(6) WITH TIME ZONE NOT NULL,
    placed_at TIMESTAMP(6) WITH TIME ZONE,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_orders_number UNIQUE(order_number),
    CONSTRAINT fk_orders_customer
       FOREIGN KEY (customer_id)
       REFERENCES customers(id),
    CONSTRAINT ck_orders_status
       CHECK (status IN ('DRAFT','PLACED')),
    CONSTRAINT ck_orders_placed_at
       CHECK (
         (status='DRAFT' AND placed_at IS NULL)
         OR
         (status='PLACED' AND placed_at IS NOT NULL)
       )
);

CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY
       PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    line_number INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    sku_snapshot VARCHAR(80) NOT NULL,
    name_snapshot VARCHAR(200) NOT NULL,
    unit_amount NUMERIC(19,2) NOT NULL,
    unit_currency VARCHAR(3) NOT NULL,

    CONSTRAINT fk_items_order
       FOREIGN KEY (order_id)
       REFERENCES customer_orders(id),

    CONSTRAINT fk_items_product
       FOREIGN KEY (product_id)
       REFERENCES products(id),

    CONSTRAINT uq_items_product
       UNIQUE(order_id,product_id),

    CONSTRAINT uq_items_line
       UNIQUE(order_id,line_number),

    CONSTRAINT ck_items_quantity
       CHECK (quantity > 0),

    CONSTRAINT ck_items_line
       CHECK (line_number > 0),

    CONSTRAINT ck_items_price
       CHECK (unit_amount >= 0)
);

CREATE INDEX idx_orders_customer_created
  ON customer_orders(customer_id,created_at DESC,id DESC);

CREATE INDEX idx_items_order_id
  ON order_items(order_id);

CREATE INDEX idx_items_product_id
  ON order_items(product_id);
```

### 14.1. PostgreSQL-Specific DDL

MySQL/Oracle/SQL Server/H2 have different identity, timestamp, boolean, and DDL syntax. Test migrations on the target engine rather than forcing a vendor-specific SQL migration to run on every embedded DB.

### 14.2. Constraints Complement Domain Rules

The domain forbids quantity<=0, negative stock, and negative price; database CHECK constraints protect data from writers bypassing the Java API. UNIQUE protects against races/duplicates across transactions.

### 14.3. Constraints Cannot Replace All Rules

A CHECK on a single Order row cannot verify that a PLACED order has at least one child in OrderItems. Domain/service/transaction logic is still required. If there are multiple external writers, triggers or an additional DB contract may be needed.

### 14.4. FKs Do Not Cascade-Delete History

Do not place ON DELETE CASCADE from orders to customers/products. References preserve transactional integrity; deactivation is the policy in this example.

### 14.5. Do Not Auto-Modify Production Schema via Hibernate Update

If using Flyway/Liquibase, run migrations and configure Hibernate validate:

```properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
```

Hibernate validate has limitations and is not guaranteed to verify every index/CHECK, so DB-specific assertions are still needed.

---

## 15. Base Data Creation Flow

Inside a JPA transaction:

```java
Customer customer =
    new Customer("buyer@example.com", "Nguyen An");

Product book = new Product(
    "BOOK-101", "JPA Handbook",
    new Money(new BigDecimal("19.50"), "USD"),
    12);

Product mouse = new Product(
    "MOUSE-20", "Wireless Mouse",
    new Money(new BigDecimal("25.00"), "USD"),
    6);

em.persist(customer);
em.persist(book);
em.persist(mouse);
em.flush();

Long customerId = customer.getId();
Long bookId = book.getId();
Long mouseId = mouse.getId();
```

### 15.1. Product and Customer Are Persisted Independently

Do not rely on cascade from CustomerOrder to create new Customers/Products. They have independent lifecycles and are typically managed by different services.

### 15.2. IDs May Be Assigned at Different Times

With IDENTITY, INSERT may happen early to obtain the generated ID. Do not write tests that depend on specific IDs or SQL timing unless it is part of the contract.

---

## 16. Creating an Order and Adding OrderItems

```java
Customer managedCustomer =
    em.find(Customer.class, customerId);

CustomerOrder order = new CustomerOrder(
    "ORD-2026-0001",
    managedCustomer,
    Instant.parse("2026-11-15T03:00:00Z")
);

Product managedBook =
    em.find(Product.class, bookId);

Product managedMouse =
    em.find(Product.class, mouseId);

order.addItem(managedBook, 2);
order.addItem(managedMouse, 1);

em.persist(order);
em.flush();
```

Logical data:

| Line | Product SKU | Qty | Snapshot Price | Line Total |
|---|---|---:|---:|---:|
| 1 | BOOK-101 | 2 | 19.50 USD | 39.00 USD |
| 2 | MOUSE-20 | 1 | 25.00 USD | 25.00 USD |
| | **Total** | | | **64.00 USD** |

### 16.1. Persisting Parent Cascades Items

`@OneToMany(cascade=ALL)` on CustomerOrder can persist children. Verify using `flush/clear/find` rather than just seeing 2 entries in the List.

### 16.2. Foreign Keys Follow Ownership

The OrderItem constructor sets `order` and `product`; the ORM writes `order_id` and `product_id` according to the owning sides.

### 16.3. Currency Rule

Both Products use USD. If the second Product uses EUR, `addItem` rejects it under the single-currency policy.

---

## 17. Why Are Snapshots Necessary?

Suppose after the Order already has the BOOK-101 line:

```java
managedBook.changePrice(
    new Money(new BigDecimal("29.00"), "USD"));

managedBook.rename("JPA Handbook 2nd Edition");
em.flush();
```

The catalog price and name change. However, the OrderItem from the earlier order must still retain:

```text
skuSnapshot   = BOOK-101
nameSnapshot  = JPA Handbook
unitPrice     = 19.50 USD
```

### 17.1. What If There Were Only a Product FK?

The history screen would show the **new** name and price, even though the customer bought with the **old** data. Totals could change after every catalog update.

### 17.2. When Is the Snapshot Captured?

This lesson chooses **when adding the item to DRAFT**. If business requires reconfirming prices at placement time, add an explicit repricing/quote-confirmation step rather than updating silently without control.

### 17.3. Do Not Let nameSnapshot Auto-Sync

Snapshots are immutable historical data by contract. To fix typos or issued documents, a separate audit/correction workflow is required rather than silent overwrites.

---

## 18. From DRAFT to PLACED

`CustomerOrder.place(now)` checks:

- The order is still DRAFT.
- It has at least one OrderItem.
- The placement timestamp is valid/non-null.
- Status transitions to PLACED.

However, Product stock requires the service to coordinate within the same transaction.

```text
create DRAFT
   |
   v
add/change/remove Items
   |
   v
place request
   |
   +--> Validate ownership/status/items
   |
   +--> Reserve stock for every Product
   |
   +--> Mark Order PLACED
   |
   +--> Flush / commit transaction
   |
   +--> On any failure: rollback all changes
```

### 18.1. Why Not Deduct Stock Just When Adding an Item?

DRAFT may be an abandoned shopping cart. This lesson chooses to deduct on place. Systems requiring an inventory hold before payment can use a StockReservation entity with an expiration period.

### 18.2. Forbid Editing PLACED Orders

Changing quantity after placing without adjusting stock corrupts data. Domain methods must protect state; application services must not mutate JPA fields via reflection or direct setters.

---

## 19. Application Service with @Transactional

An illustrative service:

```java
package demo.shop.application;

import demo.shop.domain.*;

import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

@Service
public class OrderApplicationService {

    @PersistenceContext
    private EntityManager em;

    private final Clock clock;

    public OrderApplicationService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    @Transactional
    public Long createDraft(
            Long customerId, String orderNumber) {

        Customer customer =
            em.find(Customer.class, customerId);

        if (customer == null || !customer.isActive()) {
            throw new IllegalArgumentException(
                "Customer unavailable");
        }

        CustomerOrder order = new CustomerOrder(
            orderNumber, customer, Instant.now(clock));

        em.persist(order);
        em.flush();

        return order.getId();
    }

    @Transactional
    public void addItem(
            Long orderId, Long productId, int quantity) {

        CustomerOrder order =
            em.find(CustomerOrder.class, orderId);

        Product product =
            em.find(Product.class, productId);

        if (order == null || product == null) {
            throw new IllegalArgumentException(
                "Order or product not found");
        }

        // Protect root version even when only adding a child.
        em.lock(
            order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

        order.addItem(product, quantity);
    }

    @Transactional
    public void place(Long orderId) {

        CustomerOrder order = em.createQuery(
            """
            SELECT DISTINCT o
            FROM CustomerOrder o
            LEFT JOIN FETCH o.items
            WHERE o.id = :id
            """,
            CustomerOrder.class
        )
        .setParameter("id", orderId)
        .getSingleResult();

        order.assertReadyToPlace();

        for (OrderItem item : order.getItems()) {
            // To-one Product may require additional SELECTs.
            // Fetch plan can be optimized if Items are many.
            item.getProduct().reserveStock(
                item.getQuantity());
        }

        order.place(Instant.now(clock));
        em.flush();
    }
}
```

### 19.1. @Transactional Is Not a JPA Annotation

It is a Spring transaction boundary. A method called via a Spring proxy receives transaction handling; instantiating a service with `new` does not provide proxy behavior.

### 19.2. Clock Makes Tests Deterministic

```java
@Bean
Clock clock() {
    return Clock.systemUTC();
}
```

In tests, `Clock.fixed(...)` can be injected.

### 19.3. Domain + Application Responsibilities

Order knows whether it can be placed; Product knows whether stock is sufficient; the service coordinates atomic writes and checks access rights.

### 19.4. Authorization Is Not Shown Here

The snippet only demos persistence. A real system must verify that the principal/tenant is authorized to create/edit/view Orders for the Customer, rather than trusting any arbitrary `orderId` from the client.

### 19.5. Flushing Does Not Mean Committing

`em.flush()` can surface SQL/optimistic lock errors early, but the transaction still needs to commit. Deferred constraint errors can occur at commit time.

---

## 20. Concurrent Purchases and @Version

Suppose only 1 unit of a product remains in stock. Two transactions both load `stock=1` and `version=5`.

```text
Tx A: read Product stock=1, version=5
Tx B: read Product stock=1, version=5

Tx A: reserveStock(1), stock=0
Tx B: reserveStock(1), stock=0

Tx A: UPDATE ... WHERE id=? AND version=5
Tx A: commit, version becomes 6

Tx B: UPDATE ... WHERE id=? AND version=5
Tx B: stale version -> optimistic conflict
Tx B: rollback Order and Product changes
```

### 20.1. @Version Must Be Respected by Every Writer

Write paths using native SQL/bulk JPQL can bypass automatic version checking. If an inventory job updates stock directly, a shared synchronization/locking/version policy is required.

### 20.2. Do Not Rely Only on CHECK stock>=0

A lost-update race can let two orders "succeed" while the final stock is 0. CHECK only blocks negative numbers; it does not prove there was no oversell if writers overwrite each other. Versioning/locking/atomic updates solve the concurrency contract.

### 20.3. Another Option: Pessimistic Lock

You can load Product with `LockModeType.PESSIMISTIC_WRITE` to lock the row before checking. For multiple products, acquire locks in a consistent Product ID order to reduce deadlocks. Verify on the target DBMS.

### 20.4. Another Option: Conditional UPDATE

```sql
UPDATE products
SET stock_quantity = stock_quantity - :qty,
    version = version + 1
WHERE id = :id
  AND active = TRUE
  AND stock_quantity >= :qty;
```

Affected rows = 1 means stock was deducted; 0 means insufficient stock, inactive, or Product not found. However, bulk/native updates must handle synchronization with managed entities and versioned JPA state; do not mix them carelessly with the first-level cache.

### 20.5. Retrying Properly

When an optimistic conflict occurs, roll back the transaction, create a new persistence context, reload state, and retry the use case with a bounded limit if appropriate. Never continue working on a failed context/transaction.

---

## 21. Root @Version and Child Collection Edits

`@Version` on CustomerOrder generally protects updates to the Order row itself. However, when only editing `OrderItem.quantity` or adding an Item (where the FK owning side is on the child), **do not assume** the root version automatically increments across all providers/mappings.

### 21.1. Why Should You Care?

Two clients both read DRAFT Order version 3. A edits quantity, B adds a Product. If neither write touches the root version, the application may fail to detect two operations based on stale state.

### 21.2. OPTIMISTIC_FORCE_INCREMENT

One way to express aggregate-level locking:

```java
em.lock(
    order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
```

It requires the Order's version to be incremented according to provider/transaction semantics, helping detect concurrent edits. Integration tests must verify the behavior of the specific stack.

### 21.3. Not All Operations Need the Same Lock

Reading an order can use a read-only query. Placing updates both Order and Products, requiring a clear concurrency contract. Child-edit APIs can use ETag/version optimistic checks.

---

## 22. Querying a Customer's Order List

Do not load `Customer.orders` into a huge collection just to display 20 orders. Use a JPQL projection/repository query.

```java
package demo.shop.readmodel;

import demo.shop.domain.OrderStatus;
import java.time.Instant;

public record OrderCard(
    Long id,
    String orderNumber,
    OrderStatus status,
    Instant createdAt,
    Long itemCount
) {}
```

JPQL:

```jpql
SELECT NEW demo.shop.readmodel.OrderCard(
    o.id,
    o.orderNumber,
    o.status,
    o.createdAt,
    COUNT(i.id)
)
FROM CustomerOrder o
LEFT JOIN o.items i
WHERE o.customer.id = :customerId
GROUP BY
    o.id,
    o.orderNumber,
    o.status,
    o.createdAt
ORDER BY o.createdAt DESC, o.id DESC
```

### 22.1. Why Not Fetch Items?

The list only needs Order data and itemCount. The ORM does not need to hydrate all Item entities.

### 22.2. itemCount Differs from Total Quantity and Total Amount

`COUNT(i.id)` counts lines, not units or money. `SUM(quantity)` also differs from line count. The API must name fields accurately.

### 22.3. Pagination

Apply pagination at the parent/group level, not on fetch-joined rows. For complex queries, query a page of Order IDs first and then aggregate counts by those IDs.

### 22.4. Authorization

`customerId` in WHERE must be verified against the authenticated principal or admin permissions. A SQL-correct query alone does not protect data.

---

## 23. Querying a Single Order's Details

A JPQL query fetching exactly one collection:

```jpql
SELECT DISTINCT o
FROM CustomerOrder o
LEFT JOIN FETCH o.items
WHERE o.id = :orderId
```

For order details, `getItems()` is initialized; use Item snapshot fields to build the response. If current Product info is needed, fetch the to-one or use a separate query.

### 23.1. Product Is Not Needed to Display History

`item.getSkuSnapshot()`, `getNameSnapshot()`, and `getUnitPrice()` are sufficient; reading `getProduct().getName()` both risks N+1 queries and displays the wrong current name for historical orders.

### 23.2. Avoid Returning Entities Directly from Controllers

Bidirectional Order ↔ Item relationships can cause serialization cycles; LAZY associations can fail once the transaction closes. Map to DTOs inside the service.

### 23.3. Avoid Fetch-Joining Multiple Sibling Collections

If Order later has both Items and Shipments, JOIN FETCHing both can multiply rows by `items × shipments` or hit Hibernate's multiple-bag limitation. Choose fetch plans according to cardinality.

---

## 24. Paginating Properly with Order + Items

Conceptually wrong:

```jpql
SELECT o
FROM CustomerOrder o
LEFT JOIN FETCH o.items
ORDER BY o.createdAt DESC
```

then applying `setMaxResults(20)` and expecting 20 Orders without considering collection fetch. The provider may warn, paginate in memory, or be unable to apply SQL LIMIT directly to the parent count.

**Two-phase solution:**

1. Query page IDs:

```jpql
SELECT o.id
FROM CustomerOrder o
WHERE o.customer.id = :customerId
ORDER BY o.createdAt DESC, o.id DESC
```

2. Fetch the graph for those exact page IDs:

```jpql
SELECT DISTINCT o
FROM CustomerOrder o
LEFT JOIN FETCH o.items
WHERE o.id IN :orderIds
```

3. Restore the Java list order according to `orderIds` — SQL `IN` does not guarantee order by default.
4. Write a separate count query for parent Orders:

```jpql
SELECT COUNT(o)
FROM CustomerOrder o
WHERE o.customer.id = :customerId
```

### 24.1. Avoiding N+1

If the list DTO only needs counts, use COUNT/GROUP BY rather than calling `order.getItems().size()` in a loop across many Orders. For order details, fetch one collection suited to the use case.

### 24.2. Stable Sort

`ORDER BY createdAt DESC, id DESC` provides an ID tie-breaker when multiple Orders share the same timestamp.

---

## 25. API DTOs

```java
package demo.shop.readmodel;

import demo.shop.domain.OrderStatus;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderItemResponse(
    Long id,
    int lineNumber,
    String sku,
    String name,
    int quantity,
    BigDecimal unitAmount,
    String currency,
    BigDecimal lineTotal
) {}

public record OrderResponse(
    Long id,
    String orderNumber,
    OrderStatus status,
    Instant createdAt,
    Instant placedAt,
    BigDecimal totalAmount,
    String currency,
    List<OrderItemResponse> items
) {}
```

Public records should be placed in their respective files when using real Java sources.

### 25.1. DTOs Protect the Contract

Select only the fields clients are allowed to read; do not expose the entire entity graph, internal version, Customer email, or Product stock unnecessarily.

### 25.2. Use Snapshots When Building Item Responses

`sku` and `name` come from `OrderItem.skuSnapshot/nameSnapshot`, not from the current Product.

### 25.3. Decimal Serialization

If the API requires exact monetary values, agree on BigDecimal/currency representation and JavaScript/client handling; do not rely on floating-point arithmetic for business totals.

---

## 26. Indexing by Workload

The indexes in the migration support:

- Finding a Customer by email.
- Finding a Product by SKU.
- Finding an Order by orderNumber.
- Listing Orders by customer/createdAt/id.
- Loading Items by order_id.
- Aggregating Items by product_id.

### 26.1. FKs Do Not Always Have Indexes Automatically

Some DBMSs do not automatically create indexes for every referencing FK column; design indexes around actual queries/joins.

### 26.2. Do Not Judge Solely from Annotations

Use `EXPLAIN` or execution plans on the target DB once data is large enough. Indexes improve access; they do not automatically fix N+1 queries or row multiplication.

---

## 27. Deactivating Customer/Product

### 27.1. Customer Deactivation

Use `customer.deactivate()`; previous Orders keep their `customer_id`.

### 27.2. Product Deactivation

Cannot be added to new Orders. Old OrderItems still retain `product_id` and snapshots.

### 27.3. Hard Delete Requires Policy

Do not simply call `em.remove(product)` when Items exist. FKs may block it; if deleting from catalog while preserving history is required, design retention/anonymization, snapshot-only refs, or an appropriate schema.

### 27.4. Do Not Cascade-Delete History

`CascadeType.REMOVE` from OrderItem→Product or Customer→Orders can destroy transactional data en masse.

---

## 28. Order Total and Derived Data

`CustomerOrder.total()` sums `OrderItem.lineTotal()` from unit-price snapshots:

\[
Total = \sum_{i=1}^{n} Quantity_i \times UnitPriceSnapshot_i
\]

For the example Order:

\[
2 \times 19.50 + 1 \times 25.00
= 64.00\ \mathrm{USD}
\]

### 28.1. Should total_amount Be Stored in CustomerOrder?

If lists/reports use it heavily, a total snapshot can be stored. However, that creates **derived data needing synchronization** when Items change in DRAFT. In a simple model, computing from Items avoids drift. A PLACED Order may require immutable recorded totals and discount/tax snapshots per invoicing rules.

### 28.2. Do Not Use Product.currentPrice to Calculate

Current prices fluctuate; historical transaction totals must rely on snapshots.

### 28.3. Currency Is Part of Money

An Order with mixed currencies cannot simply SUM amounts and treat it as a total. Choose a single-currency policy or exchange-rate snapshots.

---

## 29. Testing Domain Rules Without a DB

```java
package demo.shop.domain;

import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

class CustomerOrderDomainTest {

    static Money usd(String value) {
        return new Money(
            new BigDecimal(value), "USD");
    }

    static Customer customer() {
        return new Customer(
            "buyer@example.com", "Buyer");
    }

    static Product product(String sku,
                           String price, int stock) {
        return new Product(
            sku, sku, usd(price), stock);
    }

    @Test
    void cannotPlaceEmptyOrder() {
        CustomerOrder order = new CustomerOrder(
            "ORD-01", customer(), Instant.EPOCH);

        assertThrows(
            IllegalStateException.class,
            () -> order.place(Instant.EPOCH));

        assertEquals(
            OrderStatus.DRAFT, order.getStatus());
    }

    @Test
    void historicalTotalUsesSnapshotPrice() {
        CustomerOrder order = new CustomerOrder(
            "ORD-02", customer(), Instant.EPOCH);

        Product book = product(
            "BOOK", "19.50", 10);

        Product mouse = product(
            "MOUSE", "25.00", 10);

        order.addItem(book, 2);
        order.addItem(mouse, 1);

        book.changePrice(usd("99.00"));

        assertEquals(
            usd("64.00"), order.total());
    }

    @Test
    void rejectsDuplicateProduct() {
        CustomerOrder order = new CustomerOrder(
            "ORD-03", customer(), Instant.EPOCH);

        Product book = product(
            "BOOK", "10.00", 10);

        order.addItem(book, 1);

        assertThrows(
            IllegalArgumentException.class,
            () -> order.addItem(book, 2));
    }

    @Test
    void placedOrderCannotBeEdited() {
        CustomerOrder order = new CustomerOrder(
            "ORD-04", customer(), Instant.EPOCH);

        Product book = product(
            "BOOK", "10.00", 10);

        OrderItem item = order.addItem(book, 1);
        order.place(Instant.EPOCH);

        assertThrows(
            IllegalStateException.class,
            () -> order.removeItem(item));
    }

    @Test
    void cannotReserveMoreThanStock() {
        Product p = product("P", "2.00", 1);

        assertThrows(
            IllegalStateException.class,
            () -> p.reserveStock(2));

        assertEquals(1, p.getStockQuantity());
    }
}
```

### 29.1. What Unit Tests Prove

State transitions, price snapshots, duplicate Product policy, and stock checks in memory.

### 29.2. What Unit Tests Do Not Prove

JPA FK/cascade, generated IDs, database constraints, concurrency, or transaction rollback. Those belong to integration tests.

---

## 30. JPA Round-Trip Test

A test using a real `EntityManager`:

```java
@Test
void persistsOrderAndItems() {
    Customer customer =
        new Customer("c@example.com", "Customer");

    Product product = new Product(
        "SKU-001", "Book",
        new Money(new BigDecimal("10.00"), "USD"),
        5
    );

    em.persist(customer);
    em.persist(product);

    CustomerOrder order = new CustomerOrder(
        "ORD-ROUNDTRIP",
        customer,
        Instant.parse("2026-11-15T00:00:00Z")
    );

    OrderItem item = order.addItem(product, 2);

    em.persist(order);
    em.flush();

    Long orderId = order.getId();
    Long itemId = item.getId();

    assertNotNull(orderId);
    assertNotNull(itemId);

    em.clear();

    CustomerOrder loaded =
        em.find(CustomerOrder.class, orderId);

    assertNotNull(loaded);
    assertEquals(1, loaded.getItems().size());

    OrderItem restored =
        loaded.getItems().get(0);

    assertEquals(
        "SKU-001", restored.getSkuSnapshot());

    assertEquals(
        new Money(new BigDecimal("10.00"), "USD"),
        restored.getUnitPrice());

    assertEquals(
        orderId, restored.getOrder().getId());
}
```

### 30.1. Why flush/clear/find?

`em.find` in the same persistence context may return the already managed object without proving a round-trip. Clear removes it from the first-level cache; to verify physical DB columns, add SQL assertions or cache instrumentation.

### 30.2. @DataJpaTest Can Be Used

Spring Boot slices usually roll back the test transaction after the test. Do not confuse default rollback with testing commit visibility. When concurrency/multiple transactions are needed, use an appropriate harness.

### 30.3. Use the Target DBMS

H2 can run smoke tests, but migrations, locking, numeric precision, and identity behavior must be verified on PostgreSQL (or the deployment DBMS) via Testcontainers/CI.

---

## 31. Testing orphanRemoval

Procedure:

1. Persist Customer, Product, and Order with one Item.
2. Flush, save IDs.
3. Clear the persistence context.
4. Find the managed Order.
5. Remove the Item via `order.removeItem(item)` while the Order is still DRAFT.
6. Flush and clear.
7. `em.find(OrderItem.class,itemId)` must be null.
8. `em.find(Product.class,productId)` must still exist.
9. `em.find(Customer.class,customerId)` must still exist.

### 31.1. Testing Only Java List Size Reduction Is Insufficient

It does not prove the DB deleted the orphan row. You must run a real provider, flush/clear, and re-query.

### 31.2. Test the PLACED Rule Separately

A unit test must prove `removeItem` throws an error when the Order is no longer DRAFT.

---

## 32. Testing Snapshots After a Catalog Update

This is one of the most important tests:

1. Persist Product priced at 19.50 USD, named "JPA Book".
2. Create Order and Item snapshotting price/name.
3. Flush/commit.
4. In another transaction, change Product price to 22.00 and name to "JPA Book 2".
5. Reload the Item from the database.
6. Assert `Item.unitPrice=19.50` and `nameSnapshot="JPA Book"`.
7. Reload Product to assert catalog `price=22.00`, `name="JPA Book 2"`.

If the code computes totals from Product.currentPrice, this test will catch the historical amount drifting.

---

## 33. Testing Inventory Concurrency

Scenario:

```text
Product #1: stock=1, version=0

Transaction A:
  load Product #1
  reserveStock(1)

Transaction B:
  load Product #1
  reserveStock(1)

Transaction A:
  flush/commit succeeds

Transaction B:
  flush/commit optimistic conflict
  rollback

Final DB:
  Product stock=0
  exactly one successful placed order
```

### 33.1. Two Persistence Contexts/Transactions Are Required

Two `em.find(Product.class,id)` calls in the same EntityManager usually return the same managed instance and do not simulate two independent clients.

### 33.2. Seed Must Be Committed

If seed data is not yet committed inside a test-level rollback transaction, transaction B might not see the Product. Use explicit transactions / TestTransaction / TransactionTemplate appropriately.

### 33.3. Check the Exact Root Cause

Do not catch every RuntimeException and consider the test passed; verify the optimistic locking conflict per the provider/DB stack and the final state.

### 33.4. Losing Transaction Must Roll Back Order Status

There must be no PLACED Order if stock was not successfully deducted.

---

## 34. Testing Database Constraints

| Constraint | Negative test |
|---|---|
| customers.email UNIQUE | Two customers with the same normalized email |
| products.sku UNIQUE | Two Products with the same SKU |
| orders.order_number UNIQUE | Two Orders with the same orderNumber |
| items(order_id,product_id) UNIQUE | Two lines for the same product in one Order |
| items.quantity > 0 | Insert quantity=0 |
| products.stock_quantity >= 0 | Update stock=-1 |
| products.price_amount >= 0 | Insert negative price |
| item FK product_id | Item pointing to non-existent Product |
| item FK order_id | Item pointing to non-existent Order |
| order status/placedAt CHECK | PLACED but placed_at is null |

### 34.1. Bypass Domain Validation When Testing DB Constraints

If the Product constructor already forbids negative prices, use native SQL in an isolated test to verify CHECK separately; do not modify domain code to allow negative prices just to create a fixture.

### 34.2. PostgreSQL SQL Errors Put the Transaction in an Aborted State

Roll back before subsequent test assertions; inspect SQLState/constraint name rather than catching a generic exception.

### 34.3. Annotations Do Not Create Constraints in a Migration-Driven Schema

`@Column(unique=true)` is metadata; when production uses migrations, actual SQL UNIQUE constraints must exist.

---

## 35. Access Control and API

Suggested endpoints:

```text
POST   /orders
POST   /orders/{id}/items
PATCH  /orders/{id}/items/{itemId}
DELETE /orders/{id}/items/{itemId}
POST   /orders/{id}/place
GET    /orders/{id}
GET    /customers/{id}/orders?page=0&size=20
GET    /products?active=true
```

### 35.1. Do Not Blindly Trust Client-Provided IDs

The service must verify the user has permission to create/read/modify the Order for the authenticated customer/tenant. A valid Order ID does not imply access permission.

### 35.2. Do Not Let Clients Send Line Prices

Add-Item requests should include `productId` and `quantity`; the backend determines `unitPrice` from the catalog per the pricing policy. If clients send totals without server verification, errors or abuse can easily occur.

### 35.3. Preventing Duplicate Requests

`POST /orders` and `POST /orders/{id}/place` need clear idempotency semantics. Order number UNIQUE is a data layer safeguard, not enough by itself to handle timeouts/retries across requests.

### 35.4. Do Not Return Managed Entities

Use response DTOs to control serialization, security, lazy loading, and snapshot history.

---

## 36. Business Changes and Design Impact

| New Requirement | Design Direction |
|---|---|
| Vouchers/discounts | Snapshot discount per item/order |
| VAT tax | Snapshot tax rate/amount with rounding policy |
| Multiple currencies | Exchange rate snapshot and conversion rules |
| Payment | Payment entity, state machine, idempotency |
| Split shipments | Shipment/ShipmentItem and allocation |
| Multiple warehouses | Inventory/Warehouse/Reservation |
| Cancel after PLACED | Compensation/restock/refund workflow |
| Returns | Return/Refund records, never mutate original history |
| Guest checkout | Optional Customer reference or guest snapshot per policy |
| PII deletion | Anonymization/retention architecture |
| Multiple lines per Product | Change unique constraint and duplicate rule |
| Product soft delete | active flag/catalog status |
| Order total cache | Denormalized snapshot + consistency policy |
| Multi-tenant | Tenant key, authorization, composite indexes |

### 36.1. Do Not Just Add a Column and Skip Migration

Every schema change needs a data/backfill/rollout plan, especially when production already has historical Orders.

---

## 37. Practice Roadmap

1. Specify use cases and invariants before writing JPA.
2. Draw the ERD with four entities, cardinalities, and PK/FKs.
3. Define business keys/UNIQUE constraints per policy.
4. Write the Money value object and domain unit tests.
5. Write Customer/Product with active and version.
6. Write OrderItem containing quantity/price/name/SKU snapshots.
7. Write CustomerOrder as the aggregate root.
8. Define DRAFT/PLACED and Item operations.
9. Write SQL migrations and indexes.
10. Seed Customers/Products/Orders.
11. Write services to create DRAFT, add/edit/remove Items, and place.
12. Add optimistic/pessimistic concurrency policy.
13. Write DTO list/detail queries, paginating the parent properly.
14. Test mapping/constraints on the target DB.
15. Test two concurrent buyers purchasing the last unit.
16. Write a one-page explanation of trade-offs and extension directions.

---

## 38. Exercise A — Draw the ERD

Given Customer A has 3 Orders; Order #1 has 2 Items, Order #2 has 5 Items, Order #3 is empty. Product P appears in both Order #1 and #2.

Tasks:

1. Draw the cardinalities.
2. Identify tables and foreign keys.
3. Explain why Product P is not deleted when Order #1 removes its Item.
4. Explain why Order #3 can be DRAFT but cannot be PLACED.
5. Point out where quantity and unit price snapshot are stored.

---

## 39. Exercise B — Convert ManyToMany to OrderItem

A developer wrote `@ManyToMany Set<Product>` in Order.

1. State what data is missing.
2. Create the OrderItem entity.
3. Choose surrogate ID or composite key and explain why.
4. Set up FKs `order_id`, `product_id`.
5. Add quantity, lineNumber, and snapshots.
6. Design UNIQUE per Order/Product.
7. Identify owning sides and cascades.

---

## 40. Exercise C — Historical Pricing

1. Create a Product priced at 10 USD.
2. Create a DRAFT Order and buy 2.
3. Verify Item snapshot is 10.
4. Change catalog price to 20.
5. Order total must remain 20 USD, not become 40.
6. Flush/clear/find and verify again.
7. Explain when a DRAFT can be repriced.
8. Propose discount/tax snapshots if applicable.

---

## 41. Exercise D — Cascade and orphanRemoval

1. Persist an Order with two Items.
2. Verify Item IDs are generated via cascade.
3. Reload Order from a new persistence context.
4. Remove one Item while DRAFT.
5. Flush/clear.
6. The removed Item no longer exists in the DB.
7. Product and Customer still exist.
8. Try removing an Item when PLACED and verify the domain rejects it.
9. Distinguish cascade REMOVE from DB ON DELETE CASCADE.

---

## 42. Exercise E — Stock Concurrency

1. Product has stock=2.
2. Order A places an order for 2, succeeding.
3. Order B tries to buy 1 and must fail.
4. Verify A is PLACED, B remains DRAFT, stock=0.
5. Repeat with two transactions reading stock=1 simultaneously.
6. Use `@Version` to prevent lost updates.
7. Use `PESSIMISTIC_WRITE` in a separate experiment.
8. Measure behavior on PostgreSQL Testcontainers.
9. Ensure the losing transaction rolls back.
10. Propose a retry policy.

---

## 43. Exercise F — Domain Negative Cases

1. Blank Customer email is rejected.
2. Blank Product SKU is rejected.
3. Negative Money is rejected.
4. Zero or negative Quantity is rejected.
5. Duplicate Product in the same Order is rejected.
6. Mixed currencies are rejected.
7. Placing an empty order is rejected.
8. Editing a PLACED Order is rejected.
9. Adding an inactive Product is rejected.
10. Creating an Order for an inactive Customer is rejected.
11. After an exception, object state remains valid.

---

## 44. Exercise G — DB Constraints

1. Insert two Products with the same SKU.
2. Insert two Orders with the same orderNumber.
3. Insert an Item with quantity=0 via native SQL.
4. Insert a Product with stock=-1 via native SQL.
5. Insert an Item with a non-existent `order_id`.
6. Insert two Item rows with duplicate `(order_id,product_id)`.
7. Verify the exact constraint/root cause.
8. Roll back failed transactions and clean up.
9. Compare domain validation with DB guardrails.

---

## 45. Exercise H — Query and Pagination

1. Seed 100 Orders, each with 5 Items.
2. Query 20 Orders per page.
3. Use DTO `itemCount` instead of loading all Items.
4. Write an order detail query fetching one collection.
5. Observe the number of SQL statements.
6. Try JOIN FETCH Items with pagination and note the risks.
7. Switch to ID-first two-phase fetch.
8. Reorder results according to page IDs.
9. Use a separate count query.
10. Ensure Orders of other Customers are not leaked.

---

## 46. Exercise I — Preventing Duplicate Requests

1. Client sends POST create order.
2. Server commits, but the response times out.
3. Client retries with the same idempotency key.
4. Design the server to return the already created Order.
5. DB UNIQUE protects against duplicate orderNumber.
6. Test the race when two requests share the same idempotency key.
7. Define pending/completed request states if needed.
8. Explain the difference between uniqueness and idempotency.

---

## 47. Exercise J — Extension Migration

A new requirement allows the same Product to have multiple lines by warehouse.

1. Analyze the current `UNIQUE(order_id,product_id)`.
2. Propose adding `warehouse_id`.
3. Define the new uniqueness per business rules.
4. Update the domain duplicate policy.
5. Write a versioned migration.
6. Test upgrading with existing Order data.
7. Verify snapshots remain unchanged.
8. Evaluate backward compatibility during rolling deploys.

---

## 48. Exercise K — API DTOs

1. Design `CreateOrderRequest`.
2. Design `AddItemRequest` containing only `productId` and `quantity`.
3. Design `OrderCard`/`OrderResponse`.
4. Display Product snapshots from Item.
5. Do not expose the JPA entity graph directly.
6. Enforce authorization by authenticated Customer.
7. Define out-of-stock, conflict, and not-found errors.
8. Handle stale optimistic versions.
9. Place transaction boundaries for writes.

---

## 49. Exercise L — Design Report

A submission should include:

- ERD and cardinality table.
- Domain rules and state machine.
- Money/Customer/Product/Order/Item code.
- JPA mappings and owning sides.
- SQL migrations, FK/UNIQUE/CHECK.
- Order placement service with concurrency policy.
- DTO queries and pagination strategy.
- Unit tests and JPA round-trip tests.
- Price snapshot test.
- Two-transaction stock contention test.
- Document explaining why `@ManyToMany` is not used directly.

---

## 50. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Direct `@ManyToMany` | Missing quantity/price | OrderItem entity |
| Computing total from `Product.currentPrice` | Historical amounts change | Snapshot unit price |
| Not snapshotting name/SKU | Old invoices change with catalog | Item snapshots |
| Cascade REMOVE on Product | Deletes shared catalog | Do not cascade Product |
| Cascade REMOVE on Customer | Loses customer/history profiles | Do not cascade Customer |
| Not setting owning side `order` | Wrong/NULL FK | Constructor/helper |
| Allowing edits to PLACED | Corrupts history and stock | State machine |
| Using double for money | Precision errors | BigDecimal/Money |
| Not checking currency | Meaningless totals | Single currency/FX policy |
| Relying solely on `@Transactional` for stock | Overselling can occur | Version/locks |
| Root `@Version` without policy for child edits | Concurrent edits lost | Force increment/locks |
| Only `CHECK stock>=0` | Insufficient against lost updates | Concurrency contract |
| Only `@Column(unique=true)` without migration | Production lacks UNIQUE | DDL migration |
| `items.size()+1` line numbering | Collisions after deletions | max+1/ordering policy |
| Fetching all Items when listing Orders | Overfetch/N+1 | DTO query |
| Paginating collection fetch | Wrong pages/in-memory paging | Page IDs first |
| No ORDER BY tie-breaker | Unstable pages | createdAt + id |
| Returning entities via REST | Cyclic JSON/LAZY errors | DTOs |
| Deleting discontinued Products | FK/history issues | Deactivate |
| In-memory-only tests | Does not prove SQL | flush/clear/find |
| H2 create-drop-only tests | Hides migration bugs | Target DB + Flyway |
| Catching all RuntimeExceptions in concurrency | False green | Check root cause |
| API trusting arbitrary customerId | Data leakage | Authorization |

---

## 51. Completion Checklist

| Criterion | Assessment |
|---|---|
| Exactly four entities: Customer, CustomerOrder, OrderItem, Product? | Yes |
| Cardinalities and foreign keys clear? | Yes |
| OrderItem has business fields? | Yes |
| Not using `@ManyToMany` to skip quantity/price? | Yes |
| Product/Customer shared, no cascade REMOVE? | Yes |
| Order manages Items lifecycle? | Yes |
| Owning sides `order`/`product` set properly? | Yes |
| Money has amount and currency? | Yes |
| Price/SKU/name snapshotted? | Yes |
| DRAFT/PLACED invariants clear? | Yes |
| Only DRAFT allowed to edit Items? | Yes |
| No duplicate Product per policy? | Domain + UNIQUE |
| Quantity and stock valid? | Domain + DB |
| Place and stock in one transaction? | Yes |
| Concurrent order placement handled with version/lock? | Yes |
| Root version policy for child edits? | Yes |
| Generated ID not used as timestamp? | Yes |
| Migrations are the source of production schema? | Yes |
| List endpoint uses DTO/page? | Yes |
| Detail fetch tailored to need? | Yes |
| Not paginating directly on to-many fetch? | Yes |
| Unit tests protect domain? | Yes |
| Integration tests use flush/clear/find? | Yes |
| Snapshot test after price change? | Yes |
| Two-transaction concurrency test? | Yes |
| API enforces authorization? | Yes |
| Idempotency policy clear? | Yes |
| Extension directions for tax/shipping/payment stated? | Yes |

---

## 52. Misconceptions to Avoid

### 52.1. "If it's an N:N relationship, just attach @ManyToMany"

Not if the relationship carries quantity, price, and snapshots. OrderItem is an entity.

### 52.2. "Product.currentPrice is the order price"

No. The price on OrderItem is the transaction price per the capture-time policy.

### 52.3. "Cascade ALL everywhere is more convenient"

It can delete shared Customers/Products. Cascade must follow lifecycle ownership.

### 52.4. "mappedBy is the side that writes the FK"

No. That is the inverse side; `OrderItem.order` holds `order_id`.

### 52.5. "@Version on Order automatically catches all Item changes"

Not always. An aggregate concurrency policy is needed for child-only updates.

### 52.6. "@Transactional prevents overselling by itself"

No. Transactions provide atomicity, while races require versioning/locking/conditional updates.

### 52.7. "CHECK stock>=0 is enough to prevent overselling"

Not if lost updates allow two transactions to both succeed on the same stale snapshot.

### 52.8. "OrderItem only needs product_id, not snapshots"

No. The catalog changes; transactional data must remain stable.

### 52.9. "The same Product can never appear on two lines"

That is the policy of this version of the lesson. With multiple warehouses/discounts, the policy can change and requires a migration.

### 52.10. "A new Order must always have Items"

This lesson allows empty DRAFTs; only PLACED orders must have Items.

### 52.11. "Deleting inactive Products is normal"

It can break FKs/history. Deactivating is usually more suitable for transactional records.

### 52.12. "JPA entities make complete response DTOs"

No. Entity graphs have lazy loads, cycles, internal fields, and risk data leaks.

### 52.13. "Flush is commit"

No. Flush synchronizes SQL, yet the transaction can still roll back.

### 52.14. "Passing H2 tests is enough for PostgreSQL production"

No. Dialect/migrations/concurrency/constraints must be tested against the target DBMS.

---

## 53. Review Questions

1. What are the four main entities of the model?
2. What are the cardinalities of Customer–Order, Order–Item, and Item–Product?
3. Why is OrderItem not merely a join table?
4. When is direct `@ManyToMany` inappropriate?
5. Which entity do `quantity` and `unitPrice` belong to?
6. Why is `Product.price` not used to calculate totals of old Orders?
7. Why should SKU and Product name be snapshotted?
8. A Customer can have many Orders, but is `Customer.orders` mandatory?
9. Why does Product not have cascade REMOVE from Item?
10. Why does Customer not have cascade REMOVE from Order?
11. Which side writes `order_id`?
12. What is the role of `mappedBy="order"`?
13. How do cascade and orphanRemoval differ from database ON DELETE CASCADE?
14. How does a surrogate ID differ from a composite key on Item?
15. What business policy does `UNIQUE(order_id,product_id)` express?
16. When must this unique constraint be changed?
17. Why is `lineNumber` not based on `items.size()+1`?
18. How does `@OrderBy` differ from `@OrderColumn`?
19. What problem do BigDecimal/Money solve?
20. Why must Money have a currency?
21. Should scale 2 be used for every currency?
22. Is an empty DRAFT valid?
23. Is an empty PLACED order valid?
24. Why forbid editing Items after placing?
25. Which entities need changes when placing an order?
26. Why must deducting stock happen in the same transaction?
27. How do two buyers purchasing the last product cause a race?
28. How does `@Version` on Product detect conflicts?
29. Is root `@Version` sufficient for child-only edits?
30. When is `OPTIMISTIC_FORCE_INCREMENT` used?
31. When is `PESSIMISTIC_WRITE` chosen?
32. What is the advantage of a conditional SQL stock update?
33. Why must native bulk writes follow the version policy?
34. How does the business key `orderNumber` differ from the technical ID?
35. How does idempotency differ from a UNIQUE constraint?
36. Why should Products be deactivated?
37. Why should Customers be deactivated?
38. What permission checks are needed at the API layer?
39. Why not accept `total` from the client and trust it immediately?
40. Why should listing Orders use DTO/COUNT?
41. When does N+1 occur?
42. Why is paginating over a collection fetch dangerous?
43. What problem does paging IDs first solve?
44. Does SQL `IN` guarantee the input IDs' order?
45. Why is an `ORDER BY id` tie-breaker needed?
46. How do JPA integration tests differ from domain unit tests?
47. Why is `flush/clear/find` needed?
48. What needs to be tested when Product price changes?
49. How many persistence contexts does a concurrent stock test need?
50. When adding payment/warehouse/discount, which schema parts and invariants must change?

---

## 54. Summary

| Decision | Reason |
|---|---|
| CustomerOrder as aggregate root | Protects order and Items lifecycle |
| Separate OrderItem entity | Holds quantity, lineNumber, price snapshots |
| Independent Customer/Product | Shared, no cascade REMOVE |
| `@ManyToOne` on Item holds FK | Accurate bidirectional relationship mapping |
| Money with BigDecimal | Currency-aware arithmetic, avoids double |
| Price/name/SKU snapshots | Keeps history immutable when catalog changes |
| DRAFT/PLACED state machine | Prevents editing finalized transactions |
| Stock reservation in transaction | Atomic Order + Product updates |
| `@Version`/locking | Detects stock contention |
| DB UNIQUE/CHECK/FK | Protects all write paths |
| DTOs for list/detail | Reduces overfetch, avoids serialization issues |
| ID-first pagination | Paginates parents accurately |
| Flyway/Liquibase migrations | Controls production schema |
| Domain + JPA + concurrency tests | Proves correctness across layers |

### Decision Diagram

```text
                  ORDER DESIGN
                       |
                       v
        Does Order--Product carry
         quantity/price/snapshot?
                 /         \
               YES          NO
                |            |
                v            v
        OrderItem entity  Consider N:N
                |
                v
        Who owns the lifecycle?
                |
                v
      CustomerOrder aggregate
      cascade/orphanRemoval Item
                |
                v
     Product and Customer independent
         NO cascade REMOVE
                |
                v
        Snapshot price/name/SKU
                |
                v
        DRAFT ---- place ----> PLACED
                     |
                     v
         Transaction + stock update
                     |
                     v
            Version/lock policy
                     |
                     v
         DB FK/UNIQUE/CHECK/indexes
                     |
                     v
            DTO queries + tests
```

**Closing Principle:** JPA design should start from **business semantics and transaction history immutability**. Customer and Product are independent entities; CustomerOrder manages the lifecycle of OrderItems; each OrderItem carries quantity, price, and snapshot data, so it cannot be replaced by a plain `@ManyToMany`. Relationships need proper owning sides/FKs, cascades strictly within the appropriate aggregate, and database constraints to protect data from all write paths. Order placement must combine domain validation, transactions, optimistic/pessimistic concurrency strategies, and tests on a real DB. Finally, choose the right DTO/pagination/fetch plan for each screen instead of loading the entire object graph by default.
