# Initializing Hibernate with a Customer, Order, Order Line, and Product Model

A sales application needs to store customers, orders, individual order lines in an order, and products being sold. This is a suitable practice model for initializing Hibernate because it includes all the common relationships:

- A customer can have many orders.
- An order has many order lines.
- Each order line references one product.
- A product can appear in many order lines across many orders.
- An order line needs to preserve the price at the time of purchase, even when the current price of the product changes.

Through this model, we practice Hibernate configuration, entity/table mapping, primary keys and foreign keys, bidirectional relationships, owning side, cascade, orphan removal, transactions, querying, fetch plans, validation, migrations, and testing.

The model consists of four entities:

```mermaid
erDiagram
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    PURCHASE_ORDER ||--|{ ORDER_LINE : contains
    PRODUCT ||--o{ ORDER_LINE : appears_in

    CUSTOMER {
        bigint id PK
        varchar email UK
        varchar full_name
    }
    PURCHASE_ORDER {
        bigint id PK
        bigint customer_id FK
        varchar order_number UK
        varchar status
        timestamp created_at
        bigint version
    }
    ORDER_LINE {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        int line_number
        int quantity
        decimal unit_price
        varchar sku_snapshot
        varchar product_name_snapshot
    }
    PRODUCT {
        bigint id PK
        varchar sku UK
        varchar name
        decimal current_price
        boolean active
    }
```

`ORDER_LINE` is a separate entity, not merely a many-to-many join table. It stores the quantity, the selling price at the time of ordering, and snapshots of product information. This is an important design so that order history does not change when the catalog is updated.

---

## 1. Define the business domain before writing mappings

Before creating annotations, define the responsibility of each entity.

| Entity | Role | Core data |
|---|---|---|
| `Customer` | Buyer | Email, name, status |
| `PurchaseOrder` | Customer order | Order number, status, creation timestamp, version |
| `OrderLine` | A line item in an order | Product, quantity, snapshot price, sequence number |
| `Product` | Product in the catalog | SKU, name, current price, status |

### 1.1. Relationships and cardinality

- One `Customer` can have 0 to many `PurchaseOrder`s.
- Each `PurchaseOrder` belongs to exactly one `Customer`.
- One `PurchaseOrder` contains one or more `OrderLine`s once the order is confirmed according to business rules.
- Each `OrderLine` belongs to exactly one `PurchaseOrder`.
- Each `OrderLine` references exactly one `Product`.
- One `Product` can be referenced by many `OrderLine`s.

The many-to-many relationship between orders and products is implemented through `OrderLine`, because this relationship has its own attributes. You should not use a simple `@ManyToMany` when the join table needs to store quantity, unit price, line number, or snapshots.

### 1.2. Product price and order line price are two different concepts

`Product.currentPrice` is the current price in the catalog. `OrderLine.unitPrice` is the price locked in at the time of purchase.

```text
April 01:
  Product SKU-ABC currentPrice = 100.00
  Order #A-001 buys quantity 2
  OrderLine.unitPrice = 100.00

April 15:
  Product SKU-ABC currentPrice = 120.00

Order #A-001 history:
  OrderLine.unitPrice is still 100.00
  line total is still 200.00
```

If you only store `product_id` and always read the current price from `Product` when displaying an order, historical reports will change whenever the catalog changes. Therefore, you need to snapshot the selling price, and usually also the SKU/product name at the time of purchase.

### 1.3. A primary key is not a business code

`PurchaseOrder.id` is a surrogate primary key for relationships and persistence. `orderNumber` is the order code visible to users. The two values serve different purposes.

Do not use a sequence ID as a strictly gapless invoice number. Sequences can have gaps due to rollbacks, caching, pooled allocation, and multiple instances.

## 2. Prepare the Java project

You can use Hibernate directly or Spring Boot + Spring Data JPA. Both approaches use Hibernate as the persistence provider, but they differ in bootstrapping and transaction management.

In this practice section, we use modern Java, Jakarta Persistence (`jakarta.persistence`), and Hibernate ORM 6.x. If a project is using Hibernate 5, imports/APIs may belong to the `javax.persistence` namespace; do not mix the two namespace generations.

### 2.1. Suggested package structure

```text
src/main/java/com/example/shop/
  ShopApplication.java
  config/
    HibernateBootstrap.java
  domain/
    Customer.java
    Product.java
    PurchaseOrder.java
    OrderLine.java
    OrderStatus.java
  repository/
    PurchaseOrderRepository.java
  service/
    OrderApplicationService.java
  web/
    OrderController.java
    dto/
      CreateOrderRequest.java
      OrderDetailsResponse.java

src/main/resources/
  application.properties
  db/migration/
    V1__create_shop_schema.sql
```

Keep the entity/domain model separate from request/response DTOs so that the HTTP contract does not directly depend on Hibernate proxies and lazy collections.

### 2.2. Dependencies when using Hibernate directly

A plain Hibernate project typically needs:

```xml
<dependencies>
    <dependency>
        <groupId>org.hibernate.orm</groupId>
        <artifactId>hibernate-core</artifactId>
        <version>6.6.x</version>
    </dependency>

    <dependency>
        <groupId>jakarta.persistence</groupId>
        <artifactId>jakarta.persistence-api</artifactId>
        <version>3.1.0</version>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.x</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

The versions here represent illustrative version lines. Choose compatible patch releases according to the Hibernate, Jakarta Persistence, and JDBC driver in use; do not copy the `x` character as an actual Maven version. If Bean Validation needs to run at runtime, add the Jakarta Validation API and a compatible provider such as Hibernate Validator.

### 2.3. Dependencies with Spring Boot

With Spring Boot, dependencies are usually simpler:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.flywaydb</groupId>
        <artifactId>flyway-core</artifactId>
    </dependency>
</dependencies>
```

Spring Boot dependency management selects compatible versions. If overriding the Hibernate version, verify compatibility with the Boot release rather than upgrading a single dependency arbitrarily.

## 3. Configure the database and Hibernate

The example uses PostgreSQL. The database needs to be created beforehand, with credentials provided via environment/secrets.

### 3.1. application.properties for Spring Boot

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/shop
spring.datasource.username=shop_app
spring.datasource.password=change-me

spring.jpa.hibernate.ddl-auto=validate
spring.jpa.open-in-view=false
spring.jpa.show-sql=false

spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true

spring.flyway.enabled=true
```

The value `change-me` is only a local placeholder and must not be used as a production password. Production secrets must come from a managed secret manager/environment.

### 3.2. Meaning of the settings

| Setting | Role |
|---|---|
| `spring.datasource.url` | JDBC URL of the database |
| `spring.datasource.username/password` | Connection credentials |
| `hibernate.ddl-auto=validate` | Hibernate checks mappings against the existing schema |
| `spring.jpa.open-in-view=false` | Does not keep the EntityManager open until view rendering |
| `hibernate.jdbc.batch_size` | Target JDBC DML batch size |
| `hibernate.order_inserts` | Groups INSERT actions with compatible SQL shapes |
| `hibernate.order_updates` | Groups UPDATE actions with compatible SQL shapes |
| `spring.flyway.enabled` | Runs schema migrations via Flyway |

### 3.3. Why not use ddl-auto=create/update in production?

`create` can recreate the schema and cause data loss when configured accordingly; `update` is not a reliable versioned migration tool for complex changes.

Production should manage the schema with Flyway/Liquibase or an equivalent migration tool. Hibernate `validate` helps detect some mapping/schema mismatches at startup, but it does not replace migrations.

### 3.4. Dialect

Hibernate can usually detect the Dialect from JDBC metadata. Only configure `hibernate.dialect` when needed or when metadata is insufficient. Choose a Dialect matching the DBMS/version; do not copy a PostgreSQL Dialect for another database.

## 4. Relational schema design

An illustrative PostgreSQL schema:

```sql
CREATE SEQUENCE customer_seq
    START WITH 1 INCREMENT BY 50;

CREATE SEQUENCE product_seq
    START WITH 1 INCREMENT BY 50;

CREATE SEQUENCE purchase_order_seq
    START WITH 1 INCREMENT BY 50;

CREATE SEQUENCE order_line_seq
    START WITH 1 INCREMENT BY 50;

CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(254) NOT NULL UNIQUE,
    full_name VARCHAR(160) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    current_price NUMERIC(19, 2) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT ck_products_price_nonnegative
        CHECK (current_price >= 0)
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE INDEX ix_orders_customer_created
    ON purchase_orders(customer_id, created_at DESC);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    line_number INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(19, 2) NOT NULL,
    sku_snapshot VARCHAR(64) NOT NULL,
    product_name_snapshot VARCHAR(200) NOT NULL,
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT fk_lines_product
        FOREIGN KEY (product_id) REFERENCES products(id),
    CONSTRAINT uk_lines_order_number
        UNIQUE (order_id, line_number),
    CONSTRAINT ck_lines_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_lines_unit_price_nonnegative
        CHECK (unit_price >= 0)
);

CREATE INDEX ix_order_lines_product
    ON order_lines(product_id);
```

### 4.1. Why have these constraints?

- `UNIQUE customers.email`: prevents creating two customers with the same email if the business defines email as system-wide unique.
- `UNIQUE products.sku`: unique SKU code in the catalog.
- `UNIQUE purchase_orders.order_number`: non-duplicate order number.
- `UNIQUE (order_id, line_number)`: an order cannot have two lines with the same sequence number.
- `CHECK quantity > 0`: prevents zero or negative quantities.
- Foreign keys: ensures an order references an existing customer and a line references an existing order/product.

Database constraints are the final layer of protection. Bean Validation in Java improves feedback, but it does not replace data constraints in the database.

### 4.2. Why does a line store both product_id and snapshots?

`product_id` keeps the link to the current catalog for product lookups. `sku_snapshot` and `product_name_snapshot` preserve the sold item details so that order history is not altered if the product's name or SKU is changed.

If a product is discontinued, you should usually set `active=false` rather than deleting rows referenced by order lines.

### 4.3. Monetary values use NUMERIC/BigDecimal

Do not use `float` or `double` for monetary prices. Use `BigDecimal` in Java and `NUMERIC(19,2)` (or precision/scale per currency/business rule) in the database.

The rounding policy needs to be clearly defined: whether rounding applies per line, on the order total, on taxes, or by currency. The examples below use scale 2 for simplicity; multi-currency systems may require currency-specific scales.

## 5. Mapping Customer

`Customer` is standalone data in this example. Order holds the owning reference to customer via `@ManyToOne`; a `Customer.orders` collection is not mandatory if use cases do not need to navigate from a customer to all their orders.

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customers_email",
        columnNames = "email"
    )
)
public class Customer {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "customer_seq_gen"
    )
    @SequenceGenerator(
        name = "customer_seq_gen",
        sequenceName = "customer_seq",
        allocationSize = 50
    )
    private Long id;

    @Email
    @NotBlank
    @Size(max = 254)
    @Column(nullable = false, length = 254, unique = true)
    private String email;

    @NotBlank
    @Size(max = 160)
    @Column(name = "full_name", nullable = false, length = 160)
    private String fullName;

    @Column(nullable = false)
    private boolean active = true;

    protected Customer() {
        // For Hibernate.
    }

    public Customer(String email, String fullName) {
        this.email = email;
        this.fullName = fullName;
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getFullName() { return fullName; }
    public boolean isActive() { return active; }

    public void deactivate() {
        this.active = false;
    }
}
```

### 5.1. Why must the empty constructor be protected?

JPA requires a no-argument constructor with public or protected visibility. Making it protected lets Hibernate instantiate the entity while restricting application code from arbitrarily constructing empty entities.

### 5.2. Do not cascade-delete customer from order

A customer can have many orders. Deleting a customer should not automatically delete purchase history. Usually soft deactivation, retention, or anonymization processes are used according to data policy.

### 5.3. Email normalization

`@Email` validates basic formatting; it does not guarantee canonical/unique emails according to business rules. The application can trim and normalize before persisting. A database unique constraint is still needed to protect against races between two concurrent requests.

## 6. Mapping Product

Product holds catalog data and the current price.

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;

@Entity
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_products_sku",
        columnNames = "sku"
    )
)
public class Product {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_seq_gen"
    )
    @SequenceGenerator(
        name = "product_seq_gen",
        sequenceName = "product_seq",
        allocationSize = 50
    )
    private Long id;

    @NotBlank
    @Size(max = 64)
    @Column(nullable = false, length = 64, unique = true)
    private String sku;

    @NotBlank
    @Size(max = 200)
    @Column(nullable = false, length = 200)
    private String name;

    @DecimalMin("0.00")
    @Column(
        name = "current_price",
        nullable = false,
        precision = 19,
        scale = 2
    )
    private BigDecimal currentPrice;

    @Column(nullable = false)
    private boolean active = true;

    protected Product() {}

    public Product(
            String sku,
            String name,
            BigDecimal currentPrice) {
        this.sku = sku;
        this.name = name;
        changePrice(currentPrice);
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getCurrentPrice() { return currentPrice; }
    public boolean isActive() { return active; }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Product price must be non-negative"
            );
        }
        this.currentPrice = newPrice;
    }

    public void deactivate() {
        this.active = false;
    }
}
```

### 6.1. Do not cascade persist/remove through Product

OrderLine references an existing Product. Persisting an OrderLine should not recreate Product, and deleting an OrderLine must not delete Product. Therefore, `@ManyToOne` from OrderLine to Product does not use `CascadeType.ALL`.

### 6.2. Do not delete products that have history

Foreign keys from `order_lines` protect history. When a product is no longer sold, set `active=false`; if archiving/anonymizing is needed, follow a dedicated process.

## 7. Mapping PurchaseOrder

`PurchaseOrder` is the aggregate root of the order lines. It holds the customer reference, order number, status, creation timestamp, and version.

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Entity
@Table(
    name = "purchase_orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_purchase_orders_number",
        columnNames = "order_number"
    ),
    indexes = @Index(
        name = "ix_orders_customer_created",
        columnList = "customer_id, created_at"
    )
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_seq_gen"
    )
    @SequenceGenerator(
        name = "purchase_order_seq_gen",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @NotBlank
    @Size(max = 40)
    @Column(
        name = "order_number",
        nullable = false,
        unique = true,
        length = 40
    )
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private OrderStatus status = OrderStatus.DRAFT;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    @Column(nullable = false)
    private long version;

    @Valid
    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    @OrderBy("lineNumber ASC")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer) {
        setCustomer(customer);
        this.orderNumber = "ORD-" + UUID.randomUUID();
    }

    public void setCustomer(Customer customer) {
        if (customer == null || !customer.isActive()) {
            throw new IllegalArgumentException(
                "An active customer is required"
            );
        }
        this.customer = customer;
    }

    public void addLine(Product product, int quantity) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be edited"
            );
        }

        OrderLine line = new OrderLine(
            this,
            product,
            lines.size() + 1,
            quantity
        );
        lines.add(line);
    }

    public void removeLine(OrderLine line) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be edited"
            );
        }

        if (lines.remove(line)) {
            line.detachFromOrder();
        }
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be confirmed"
            );
        }
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }
        status = OrderStatus.CONFIRMED;
    }

    @PrePersist
    void onCreate() {
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public long getVersion() { return version; }

    public List<OrderLine> getLines() {
        return List.copyOf(lines);
    }

    public BigDecimal totalAmount() {
        return lines.stream()
            .map(OrderLine::lineTotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

### 7.1. Why is OrderLine a collection of PurchaseOrder?

Order owns the lifecycle of its order lines. If a line is removed from a draft order, that line has no independent meaning, so `orphanRemoval=true` fits this lifecycle.

### 7.2. Why is Customer a LAZY ManyToOne?

An order belongs to a customer. To-one associations in JPA can default to EAGER, so explicitly declaring `LAZY` avoids loading the customer for every use case that does not need it.

### 7.3. Why use @Version?

`@Version` supports optimistic locking. If two transactions edit the same order concurrently, Hibernate uses the version column to detect updates based on a stale version. It does not replace business rules or pessimistic locking when the business requires it.

### 7.4. getLines() returns a copy

Do not expose a mutable collection to code outside the aggregate. Callers can read the list, while changes must go through `addLine`/`removeLine` to maintain invariants and the owning side.

In real examples, `List.copyOf(lines)` iterates over the collection and can initialize a lazy collection. Only call it within a transaction/service that has intentionally loaded the lines.

### 7.5. Order total can be calculated from lines

`totalAmount()` computes the sum of line totals in memory. This is a simple choice for small orders. If there are discounts, taxes, shipping, currency conversion, or immutable totals, model those components and define a rounding policy. Do not treat this total as an immutable financial snapshot if business rules can change.

## 8. Mapping OrderLine: association entity

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;

@Entity
@Table(
    name = "order_lines",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_lines_order_number",
        columnNames = {"order_id", "line_number"}
    ),
    indexes = @Index(
        name = "ix_order_lines_product",
        columnList = "product_id"
    )
)
public class OrderLine {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_line_seq_gen"
    )
    @SequenceGenerator(
        name = "order_line_seq_gen",
        sequenceName = "order_line_seq",
        allocationSize = 50
    )
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Min(1)
    @Column(name = "line_number", nullable = false)
    private int lineNumber;

    @Min(1)
    @Column(nullable = false)
    private int quantity;

    @NotNull
    @Column(
        name = "unit_price",
        nullable = false,
        precision = 19,
        scale = 2
    )
    private BigDecimal unitPrice;

    @NotBlank
    @Size(max = 64)
    @Column(name = "sku_snapshot", nullable = false, length = 64)
    private String skuSnapshot;

    @NotBlank
    @Size(max = 200)
    @Column(
        name = "product_name_snapshot",
        nullable = false,
        length = 200
    )
    private String productNameSnapshot;

    protected OrderLine() {}

    OrderLine(
            PurchaseOrder order,
            Product product,
            int lineNumber,
            int quantity) {
        if (order == null) {
            throw new IllegalArgumentException("Order is required");
        }
        if (product == null || !product.isActive()) {
            throw new IllegalArgumentException(
                "An active product is required"
            );
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        this.order = order;
        this.product = product;
        this.lineNumber = lineNumber;
        this.quantity = quantity;
        this.unitPrice = product.getCurrentPrice();
        this.skuSnapshot = product.getSku();
        this.productNameSnapshot = product.getName();
    }

    void detachFromOrder() {
        this.order = null;
    }

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getLineNumber() { return lineNumber; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
    public String getSkuSnapshot() { return skuSnapshot; }
    public String getProductNameSnapshot() {
        return productNameSnapshot;
    }

    public BigDecimal lineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

### 8.1. Owning side of the Order–OrderLine relationship

In this mapping:

- `PurchaseOrder.lines` uses `mappedBy = "order"`, so it is the inverse side.
- `OrderLine.order` has `@JoinColumn(name = "order_id")`, so it is the owning side.
- Hibernate uses the owning side to write the foreign key.

When adding a line, you must set `OrderLine.order` properly. Adding an object to `PurchaseOrder.lines` without updating the owning side can prevent the FK from being written as intended.

### 8.2. Owning side of the OrderLine–Product relationship

`OrderLine.product` is the owning side because it holds `product_id`. There is no need to add a `Product.orderLines` collection if use cases do not need reverse navigation. In the database, the relationship is still one product referenced by many order lines.

### 8.3. Orphan removal applies only to child lifecycles

`orphanRemoval=true` on `PurchaseOrder.lines` means a line removed from the collection can be deleted when the persistence context flushes. Do not enable orphan removal on Product or Customer because they have independent histories and lifecycles.

### 8.4. Why does a line keep name/SKU snapshots?

A product may change its name or SKU code. Old orders need to display information as of the time of sale. Snapshots do not replace the product FK; they supplement immutable historical data according to business rules.

## 9. Enum and order status

```java
package com.example.shop.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    PAID,
    SHIPPED,
    CANCELLED
}
```

Mapping:

```java
@Enumerated(EnumType.STRING)
@Column(nullable = false, length = 24)
private OrderStatus status;
```

Use `EnumType.STRING` to store readable status names. Avoid `EnumType.ORDINAL` for business statuses because adding/reordering enum constants can alter the meaning of stored numeric values.

If an enum constant needs to be renamed in the future, there must be a data migration and rollout compatibility plan. Enum values stored in the DB are part of the schema contract.

## 10. Cascade rules and data deletion

A reasonable configuration for the model:

| Relationship | Suggested cascade | Reason |
|---|---|---|
| PurchaseOrder → OrderLine | PERSIST/MERGE or ALL per aggregate ownership | Line lives with the order |
| PurchaseOrder → Customer | No cascade remove | Customer has an independent lifecycle |
| OrderLine → Product | No cascade | Product belongs to the catalog |
| Customer → PurchaseOrder | No collection/cascade needed in this mapping | Avoid deleting order history |
| Product → OrderLine | No cascade remove | Do not delete purchase history |

### 10.1. Cascade is not a SQL JOIN

`CascadeType.PERSIST` means the persist operation is propagated to related entities according to lifecycle rules. It does not mean Hibernate always JOINs that table when reading.

### 10.2. Cascade REMOVE is dangerous with ManyToOne

If you put `CascadeType.ALL` from `OrderLine` to `Product`, deleting a line can cascade to Product. This is very dangerous because Product may be referenced by many orders.

### 10.3. CascadeType.ALL inside an aggregate

`PurchaseOrder` owns `OrderLine`, so `ALL` can be appropriate if all lines truly exist only within the order's lifecycle. If the domain has an independent line workflow, choose specific cascades.

## 11. Creating an order in one transaction

The service is where business rules are validated, Customer/Product are loaded, and the aggregate is created.

Request DTO:

```java
package com.example.shop.web.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record CreateOrderRequest(
    @NotNull Long customerId,
    @NotEmpty List<@Valid LineRequest> lines
) {
    public record LineRequest(
        @NotNull Long productId,
        @Min(1) int quantity
    ) {}
}
```

Service:

```java
package com.example.shop.service;

import com.example.shop.domain.*;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final EntityManager entityManager;

    public OrderApplicationService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public Long createOrder(CreateOrderRequest request) {
        Customer customer = entityManager.find(
            Customer.class,
            request.customerId()
        );

        if (customer == null || !customer.isActive()) {
            throw new EntityNotFoundException(
                "Active customer not found"
            );
        }

        PurchaseOrder order = new PurchaseOrder(customer);

        for (CreateOrderRequest.LineRequest lineRequest
                : request.lines()) {

            Product product = entityManager.find(
                Product.class,
                lineRequest.productId()
            );

            if (product == null || !product.isActive()) {
                throw new EntityNotFoundException(
                    "Active product not found: "
                        + lineRequest.productId()
                );
            }

            order.addLine(product, lineRequest.quantity());
        }

        entityManager.persist(order);

        // Sequence IDs are usually allocated before INSERT.
        // No need to flush just to get the ID in this case.
        return order.getId();
    }
}
```

This is a practice skeleton. Real projects may use repositories instead of `EntityManager` directly, while keeping similar transaction boundaries and domain rules.

### 11.1. Why load Product inside the transaction?

The service checks that the product exists/is active and reads the current price at line creation time. All operations belong to the same unit of work.

If you need to guarantee the price does not change between reading and finalizing the order under concurrency, you must define the business rule and locking/version policy. Simply reading the current price and persisting the line does not automatically resolve all race conditions.

### 11.2. Avoiding N+1 in a loop

The example above calls `entityManager.find(Product.class, productId)` for each line. The first-level cache reuses the same product ID within a persistence context, but many distinct product IDs can still produce multiple SELECTs.

For requests containing many lines, you can preload all products in one query `WHERE id IN :ids`, verify all IDs are present, and build an ID → Product map. This reduces the number of SELECTs.

### 11.3. Do not trust prices from the client

The request only sends `productId` and `quantity`. Do not accept `unitPrice` from the client as the authoritative price. The server reads the verified catalog price and snapshots it into `OrderLine.unitPrice`.

If a product has pricing by customer contract, promotion, or currency, compute the price in a server-side pricing service and snapshot the result.

### 11.4. Do not let the client set the status directly

A create request should not let the client pass `PAID` or `SHIPPED`. Statuses must change through use cases with their own authorization and transition rules.

## 12. Calculating totals and confirming the order

A draft order can allow adding/removing lines. When confirming, you need to verify there is at least one line and apply business rules.

Example:

```java
@Transactional
public void confirmOrder(Long orderId) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class,
        orderId
    );

    if (order == null) {
        throw new EntityNotFoundException(
            "Order not found: " + orderId
        );
    }

    order.confirm();
}
```

Hibernate dirty checking detects that `status` changed and issues an UPDATE at flush/commit.

### 12.1. Optimistic locking

`@Version` on `PurchaseOrder` helps detect two concurrent requests modifying the same order. If transactions A and B both read version 3 and A commits version 4, B's update with version 3 will not match and Hibernate reports an optimistic locking failure.

The application can return HTTP 409 Conflict or apply a business-defined retry.

### 12.2. Quantity and product availability

The current model only checks whether the product is active and does not manage stock. If adding inventory, you need to design atomic reservation/decrement, avoiding read-then-update of quantity without appropriate locking/versioning or conditional updates.

### 12.3. Price and rounding

`unitPrice × quantity` produces the line total. If there are discounts/taxes, decide whether to snapshot each component or recalculate by rule version. Do not use floating point.

## 13. Querying order data

### 13.1. Finding orders by customer

HQL:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.customer.id = :customerId
    order by o.createdAt desc
    """,
    PurchaseOrder.class
)
.setParameter("customerId", customerId)
.getResultList();
```

Hibernate translates the association path `o.customer.id` into a condition on the appropriate foreign key.

### 13.2. Loading order details

A query with a specific fetch plan:

```java
PurchaseOrder order = entityManager.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    join fetch o.customer
    left join fetch o.lines line
    left join fetch line.product
    where o.id = :id
    """,
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
```

This query fits a single order detail with a bounded number of lines. For list pagination, avoid large collection fetch joins because joined rows can multiply and make pagination incorrect or expensive.

### 13.3. DTO projection for lists

```java
public record OrderListRow(
    Long id,
    String orderNumber,
    OrderStatus status,
    Instant createdAt,
    String customerName
) {}
```

Query:

```java
List<OrderListRow> rows = entityManager.createQuery(
    """
    select new com.example.shop.web.dto.OrderListRow(
        o.id,
        o.orderNumber,
        o.status,
        o.createdAt,
        c.fullName
    )
    from PurchaseOrder o
    join o.customer c
    where c.id = :customerId
    order by o.createdAt desc, o.id desc
    """,
    OrderListRow.class
)
.setParameter("customerId", customerId)
.setMaxResults(20)
.getResultList();
```

Projection fetches only the fields needed for the list, without needing to load the full entity graph.

## 14. Repositories with Spring Data JPA

If using Spring Data JPA, you can define:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByCustomerIdOrderByCreatedAtDesc(
        Long customerId,
        Pageable pageable
    );

    @EntityGraph(attributePaths = {"customer", "lines", "lines.product"})
    Optional<PurchaseOrder> findWithDetailsById(Long id);
}
```

`@EntityGraph` describes the associations to fetch for a use case. The provider may use a JOIN or secondary SELECT depending on the query/mapping/version; inspect the actual SQL instead of assuming a single query.

### 14.1. Do not return entities directly from REST

Controllers should return DTOs:

```java
public record OrderDetailsResponse(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    List<OrderLineResponse> lines
) {
    public record OrderLineResponse(
        String sku,
        String productName,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal lineTotal
    ) {}
}
```

Map the DTO inside the service transaction after loading the needed data. This prevents JSON serializers from triggering lazy loading outside a transaction and keeps the response contract independent of persistence mappings.

### 14.2. Open Session in View

For REST APIs, it is common to configure:

```properties
spring.jpa.open-in-view=false
```

When OSIV is disabled, unloaded lazy associations must be handled within the service transaction. This clarifies fetch plans and prevents unexpected queries during serialization.

## 15. Bootstrapping Hibernate directly with SessionFactory

Without Spring Boot, Hibernate can be initialized via `StandardServiceRegistry` and `MetadataSources`.

Example:

```java
import org.hibernate.SessionFactory;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

public final class HibernateBootstrap {

    public static SessionFactory buildSessionFactory() {
        StandardServiceRegistry registry =
            new StandardServiceRegistryBuilder()
                .applySetting(
                    "hibernate.connection.driver_class",
                    "org.postgresql.Driver"
                )
                .applySetting(
                    "hibernate.connection.url",
                    System.getenv("DB_URL")
                )
                .applySetting(
                    "hibernate.connection.username",
                    System.getenv("DB_USERNAME")
                )
                .applySetting(
                    "hibernate.connection.password",
                    System.getenv("DB_PASSWORD")
                )
                .applySetting(
                    "hibernate.jdbc.batch_size",
                    "50"
                )
                .applySetting(
                    "hibernate.hbm2ddl.auto",
                    "validate"
                )
                .build();

        try {
            return new MetadataSources(registry)
                .addAnnotatedClass(Customer.class)
                .addAnnotatedClass(Product.class)
                .addAnnotatedClass(PurchaseOrder.class)
                .addAnnotatedClass(OrderLine.class)
                .buildMetadata()
                .buildSessionFactory();
        } catch (RuntimeException ex) {
            StandardServiceRegistryBuilder.destroy(registry);
            throw ex;
        }
    }
}
```

The example illustrates core settings. Production must manage the `SessionFactory` lifecycle as a long-lived singleton, not recreate it per request.

### 15.1. SessionFactory is a heavyweight object

`SessionFactory` holds metadata, mappings, services, and often cache infrastructure. Create it once at application startup and close it at shutdown.

`Session` is a shorter-lived unit of work, typically bound to a transaction or use case. Do not share a Session concurrently across threads.

### 15.2. Using Session and transactions

```java
SessionFactory sessionFactory =
    HibernateBootstrap.buildSessionFactory();

try {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        try {
            Customer customer = session.find(
                Customer.class,
                1L
            );

            // Execute use case within transaction.
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
} finally {
    sessionFactory.close();
}
```

This is an example of resource management with try/finally. A real application should establish a dedicated transaction boundary and avoid placing business logic in the bootstrap class.

### 15.3. Registering annotated entities

If you forget `addAnnotatedClass(OrderLine.class)`, Hibernate may not recognize that entity's mapping and startup/metadata validation will fail when the mapping is referenced. With package scanning, ensure the classpath/package is configured properly.

## 16. Bootstrapping via JPA EntityManagerFactory

Hibernate can also run as a JPA provider via `Persistence.createEntityManagerFactory`, usually requiring `META-INF/persistence.xml`.

Minimal example:

```xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="shop-unit">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>com.example.shop.domain.Customer</class>
        <class>com.example.shop.domain.Product</class>
        <class>com.example.shop.domain.PurchaseOrder</class>
        <class>com.example.shop.domain.OrderLine</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/shop"/>
            <property name="hibernate.hbm2ddl.auto"
                      value="validate"/>
        </properties>
    </persistence-unit>
</persistence>
```

Real credentials and JDBC URLs should be passed from deployment/container configuration, not hardcoded as secrets in XML.

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("shop-unit");

try {
    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();

        // JPA operations

        em.getTransaction().commit();
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
} finally {
    emf.close();
}
```

In a Spring Boot application, the container manages the EntityManagerFactory and transaction manager; do not create/close factories inside each service method.

## 17. Entity lifecycle in the create-order use case

When running the service:

1. `entityManager.find(Customer.class, id)` returns a managed Customer in the persistence context.
2. Each Product is found and becomes managed.
3. `PurchaseOrder` is a transient/new entity.
4. `order.addLine()` creates new OrderLine instances and sets owning sides.
5. `entityManager.persist(order)` makes Order managed and cascades persist to lines.
6. Hibernate schedules INSERT actions.
7. On flush/commit, Hibernate emits SQL.
8. Database constraints verify FK/unique/check rules.
9. The transaction commits successfully, and rows become durable according to DB semantics.

Diagram:

```mermaid
flowchart TD
    A["Load Customer"] --> B["Load Products"]
    B --> C["Create PurchaseOrder"]
    C --> D["Create OrderLine objects"]
    D --> E["Set OrderLine.order and product"]
    E --> F["persist(order)"]
    F --> G["Cascade PERSIST to lines"]
    G --> H["Flush: INSERT order + lines"]
    H --> I{"Constraints pass?"}
    I -- "No" --> J["Rollback"]
    I -- "Yes" --> K["Commit"]
```

### 17.1. Transient, managed, detached, removed

- **Transient:** a new object not yet part of a persistence context.
- **Managed:** Hibernate tracks state; changes are dirty-checked.
- **Detached:** an object that was managed, but the Session/EntityManager was closed/cleared.
- **Removed:** an entity marked for deletion on flush/commit.

Understanding the lifecycle helps avoid calling `persist`/`merge` arbitrarily or using detached entities as if they were still tracked.

### 17.2. persist and merge

`persist()` is for new entities. `merge()` copies the state of a detached/new object into a managed instance and returns that managed instance. Do not assume merge is a faster update method or that the input object becomes managed.

### 17.3. Dirty checking

With a managed `PurchaseOrder`:

```java
order.confirm();
```

You do not need to call `save()` again for Hibernate to detect changes within an active transaction. Dirty checking detects that the `status` field changed and generates an UPDATE on flush.

## 18. Transaction boundaries and exception handling

The service method should encompass the entire create-order use case:

```java
@Transactional
public Long createOrder(CreateOrderRequest request) {
    // Load customer/products
    // Validate
    // Build aggregate
    // Persist
    return order.getId();
}
```

If a Product does not exist or a constraint is violated, the transaction should roll back the entire order creation.

### 18.1. Do not swallow exceptions after a transaction has failed

Some database errors leave the transaction in an aborted/rollback-only state. Catching an exception and continuing to write in the same transaction can cause secondary errors or commit failures.

### 18.2. Unique race conditions

Two requests can both check that an email/order number does not yet exist and then insert concurrently. Application pre-checks are not enough; database unique constraints are the final guard. Catch the exception and translate it into an appropriate conflict/business error.

### 18.3. Read-only transactions

Query services can use `@Transactional(readOnly = true)` to express intent and enable optimizations on some stacks. This is not an authorization mechanism or a guarantee that the database forbids all writes in every provider/configuration.

## 19. Validation in the application and database

Bean Validation:

- `@NotBlank`: non-blank string according to the validator.
- `@Email`: email format check according to the validator.
- `@Size`: length bounds.
- `@Min(1)`: positive quantity.
- `@DecimalMin("0.00")`: non-negative price.
- `@NotNull`: required value.

Database constraints:

- `NOT NULL`.
- `UNIQUE`.
- `CHECK`.
- `FOREIGN KEY`.

The two layers have different roles:

| Layer | Purpose |
|---|---|
| Request validation | Return user-friendly errors before reaching persistence |
| Domain validation | Protect invariants inside the use case |
| Bean Validation/JPA lifecycle | Validate entities when validation integration is enabled |
| Database constraints | Protect data against concurrency and all writers |

Do not rely solely on request validation because entities can be created by batch jobs, message consumers, admin jobs, or another service.

## 20. Concurrency and locking

### 20.1. Optimistic locking with @Version

`PurchaseOrder.version` is incremented by Hibernate when updating the entity. If another transaction has already updated the version, the old transaction's UPDATE no longer matches.

You can catch `OptimisticLockException`/Spring's translated exception and return HTTP 409 or ask the client to reload.

### 20.2. Pessimistic locking

When a row lock is needed in a specific use case:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE
);
```

The database applies the appropriate lock per Dialect/DBMS. You need to set transaction timeouts, lock ordering, and deadlock handling. Do not hold pessimistic locks across network calls.

### 20.3. Stock/inventory is not yet modeled

The four entities in this article do not yet include an inventory/reservation table. Do not add a stock quantity directly onto Product and update it with read-modify-write without concurrency control. When extending, use atomic updates, optimistic/pessimistic locks, or an inventory ledger/reservation model.

## 21. Fetching and avoiding N+1

Mappings should favor lazy loading for associations not needed in every use case. Fetch plans are chosen per query.

### 21.1. The N+1 problem

Querying 100 orders and reading `order.customer.fullName` in a loop can generate 1 SELECT for orders + 100 SELECTs for customers.

### 21.2. Fetch join for details

An order detail view can fetch the customer and lines/product in one query when cardinality is small:

```java
select distinct o
from PurchaseOrder o
join fetch o.customer
left join fetch o.lines line
left join fetch line.product
where o.id = :id
```

### 21.3. Projection for lists

List endpoints usually only need order number, date, status, and customer name. Use a DTO projection instead of loading lines and Product entities.

### 21.4. Batch fetching

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

This can reduce the number of lazy SELECTs when loading multiple associations of the same type. However, batch fetching does not replace designing response shapes and pagination.

### 21.5. Do not fetch multiple large collections at once

Joining multiple collections can multiply rows or hit `MultipleBagFetchException`. Split queries or use appropriate projections.

## 22. Indexes and query performance

Key indexes:

- `customers(email)` unique.
- `products(sku)` unique.
- `purchase_orders(order_number)` unique.
- `purchase_orders(customer_id, created_at)` for customer order history.
- `order_lines(order_id, line_number)` unique and serves loading lines by order.
- `order_lines(product_id)` serves finding sales history by product.

Do not create an index on every column. Indexes increase INSERT/UPDATE cost and storage. Inspect query patterns and execution plans to choose composite indexes and column order.

### 22.1. Customer order history query

```sql
SELECT id, order_number, status, created_at
FROM purchase_orders
WHERE customer_id = ?
ORDER BY created_at DESC
LIMIT 20;
```

The index `(customer_id, created_at)` supports filtering and sorting in many DBMSs/workloads. Add `id DESC` to the index if query ordering needs a tie-breaker and the plan benefits; verify with the DBMS.

### 22.2. Lines-by-order query

```sql
SELECT *
FROM order_lines
WHERE order_id = ?
ORDER BY line_number;
```

The unique index `(order_id, line_number)` can serve both lookup and ordering. You do not need a separate index on `order_id` if the composite index already has a matching leading column, though confirm the plan and DBMS.

## 23. Batch writes and sequence allocation

The entities use `GenerationType.SEQUENCE` with `allocationSize=50`, enabling Hibernate to preallocate IDs and batch INSERTs.

Configuration:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

### 23.1. Why does IDENTITY often limit insert batching?

With IDENTITY, Hibernate needs to execute the INSERT to obtain the generated key. Sequence can allocate IDs beforehand, allowing inserts to be grouped until flush.

### 23.2. allocationSize and batch_size are not the same thing

- `allocationSize`: number of IDs Hibernate allocates in one block per optimizer.
- `hibernate.jdbc.batch_size`: number of DML operations Hibernate attempts to group into a JDBC batch.
- Flush interval: number of entities held in the persistence context before flush/clear.

They may both be 50 in the example, but they serve different purposes.

### 23.3. Verify sequence DDL

When using a pooled optimizer, the physical sequence increment must be compatible with the allocation size/optimizer for the Hibernate version. The DDL migration earlier used `INCREMENT BY 50` as an example; check runtime/schema validation before production.

### 23.4. Flush/clear for imports

```java
@Transactional
public void importProducts(List<ProductInput> inputs) {
    int interval = 50;

    for (int i = 0; i < inputs.size(); i++) {
        ProductInput input = inputs.get(i);
        entityManager.persist(
            new Product(
                input.sku(),
                input.name(),
                input.price()
            )
        );

        if ((i + 1) % interval == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }
}
```

Flush sends pending SQL to the database within the transaction; clear detaches managed entities to reduce memory. Flush does not commit. The example above is still one large transaction; very large imports may need chunked transactions and checkpoints/retries.

## 24. Auditing and order history

You can add Envers or an audit table for Customer/Product/Order changes. However, distinguish between:

- OrderLine snapshots are the business history of the purchase transaction.
- Envers is the history of entity state changes.
- Application audit log records who performed an action, when, and via which use case.

Once an order is CONFIRMED, you usually should not allow directly editing lines as if it were a draft. If a refund/correction is needed, create an adjustment/credit note or an audited domain event rather than silently mutating history.

Bulk HQL/native SQL can bypass entity lifecycle events/Envers; account for this when extending.

## 25. Testing mappings and use cases

### 25.1. Testing graph persistence

An integration test can:

1. Persist Customer.
2. Persist Product.
3. Create PurchaseOrder.
4. Add two OrderLines.
5. Persist the order.
6. Flush and clear.
7. Reload the order with associations.
8. Verify FK, quantity, snapshot price, and total.

Skeleton example:

```java
@Test
@Transactional
void createsOrderWithLines() {
    Customer customer =
        new Customer("alice@example.com", "Alice");

    Product product =
        new Product(
            "SKU-100",
            "Keyboard",
            new BigDecimal("50.00")
        );

    entityManager.persist(customer);
    entityManager.persist(product);
    entityManager.flush();

    PurchaseOrder order = new PurchaseOrder(customer);
    order.addLine(product, 2);
    entityManager.persist(order);

    entityManager.flush();
    Long orderId = order.getId();

    entityManager.clear();

    PurchaseOrder reloaded = entityManager.find(
        PurchaseOrder.class,
        orderId
    );

    assertEquals(OrderStatus.DRAFT, reloaded.getStatus());
    assertEquals(1, reloaded.getLines().size());
    assertEquals(
        new BigDecimal("100.00"),
        reloaded.totalAmount()
    );
}
```

The skeleton needs appropriate fixture/test setup. When testing lazy collections, the test transaction is still open so they are accessible; add an HTTP integration test to verify the DTO/serialization boundary.

### 25.2. Testing orphan removal

- Create an order with two lines.
- Remove one line via the domain helper.
- Flush.
- Verify the corresponding row was deleted.
- Verify the product still exists.

### 25.3. Testing foreign keys and unique constraints

- Two customers with the same email: rejected by the database.
- Two products with the same SKU: rejected by the database.
- A line referencing a non-existent product: rejected by FK.
- Two lines with the same line number in one order: rejected by unique constraint.

### 25.4. Testing snapshot price

- Create a product with current price 50.
- Create an order line with quantity 2.
- Change the Product price to 60 and commit.
- Reload the order line.
- Verify the snapshot unit price is still 50 and the line total is still 100.

### 25.5. Testing optimistic locking

Two transactions read the same order version, both modify status/fields, and commit. Verify the stale transaction does not overwrite the newer state.

### 25.6. Testing schema validation

Boot the application with Flyway migrations and Hibernate `ddl-auto=validate`. This test catches mapping/DDL mismatches on a real database or production-like Testcontainers.

## 26. Common mistakes when initializing the model

### 26.1. Using @ManyToMany for Order–Product

Unsuitable when the relationship needs quantity, unit price, line number, and product snapshots. Use an `OrderLine` association entity.

### 26.2. Putting the owning side on the wrong end

`PurchaseOrder.lines` is the inverse side; `OrderLine.order` has `@JoinColumn`. You must assign the owning side for the FK to be written.

### 26.3. Forgetting the no-arg constructor

JPA requires a public/protected no-arg constructor for entities.

### 26.4. Using CascadeType.ALL on every association

This can delete Product or Customer when deleting an OrderLine/Order. Only cascade according to aggregate ownership.

### 26.5. Deleting Customer/Product that has history

Foreign keys may block deletion; cascade remove can destroy history. Usually use a deactivate/archive/retention policy.

### 26.6. Storing monetary prices as double

Floating-point errors can make order totals inaccurate. Use `BigDecimal` and `NUMERIC`/`DECIMAL`.

### 26.7. Storing only product_id without snapshots

Changes to current price/name/SKU will make historical orders display incorrect information for the time of purchase.

### 26.8. Using EnumType.ORDINAL

Adding/reordering enum constants can alter the meaning of stored ordinal values. Use `STRING` and migrations when renaming.

### 26.9. Exposing mutable entity collections publicly

Code outside the aggregate can break bidirectional relationships and invariants. Use helper methods and deliberate read-only views/copies.

### 26.10. Lombok @Data on entities

`equals`, `hashCode`, and `toString` can traverse lazy associations, cause recursion, trigger SQL, or change hashes when IDs are assigned. Design equality intentionally around identity/business keys; do not apply `@Data` mechanically.

### 26.11. Fetching everything EAGER

Can cause secondary selects, N+1, and overfetching. Prefer LAZY and per-use-case fetch plans.

### 26.12. Returning entities directly from REST controllers

Jackson can trigger lazy loading, expose internal fields, and couple the response to persistence mappings. Map DTOs inside the service transaction.

### 26.13. Using ddl-auto=update as production migration

Lacks proper migration history/rollout strategy. Use Flyway/Liquibase and Hibernate validate.

### 26.14. Using IDENTITY and expecting insert batching

IDENTITY typically requires immediate INSERT to retrieve the generated key. Sequence/UUID may be better suited for bulk inserts.

### 26.15. Not checking concurrency when creating orders

Reading price/stock and then writing the order does not guarantee invariants under concurrent requests. Appropriate locking, versioning, or atomic operations are needed.

## 27. Roadmap for extending the model

The initial model can be expanded by business needs:

| New requirement | Component that can be added |
|---|---|
| Shipping address | ShippingAddress value object or snapshot entity |
| Payment | Payment, PaymentAttempt, Refund |
| Promotions | Promotion, OrderDiscount |
| Taxes/fees | TaxLine, ShippingCharge |
| Inventory | InventoryItem, StockReservation |
| Returns | ReturnOrder, ReturnLine |
| Audit | Envers/revision entity or audit events |
| Multi-currency | Currency code, exchange rate snapshot |
| Multi-tenancy | Tenant identity and isolation strategy |
| Outbox/event publishing | OutboxEvent in the same transaction writing the order |

Do not add everything up front. Each entity/relationship needs a clear lifecycle, ownership, constraints, and use cases.

### 27.1. Address snapshot

Customer addresses can change. Historical orders usually need to retain the shipping/billing address at the time of ordering, so address fields can be snapshotted onto the order or an embeddable value object.

### 27.2. Payment is not a simple attribute of Order

An order can have multiple payment attempts/refunds. As payment workflows grow, a separate entity model and state machine are clearer than a `paid=true` column.

### 27.3. Product catalog and order history have different lifecycles

Products can be deactivated, repriced, or renamed; `OrderLine` snapshots preserve transaction data. Do not cascade-delete the catalog through order history.

## 28. Pre-run application checklist

### Configuration

- [ ] Hibernate/Jakarta namespaces and versions are compatible.
- [ ] JDBC driver matches the DBMS/version.
- [ ] URL/credentials are configured via environment/secrets.
- [ ] SessionFactory/EntityManagerFactory is managed as long-lived.
- [ ] Hibernate ddl-auto is appropriate for the environment.
- [ ] Migration tool has created the schema.

### Mapping

- [ ] Four entities are registered/scanned.
- [ ] Primary keys and sequences are correct.
- [ ] `OrderLine.order` is the owning side.
- [ ] `OrderLine.product` holds the product FK.
- [ ] `PurchaseOrder.lines` uses `mappedBy` properly.
- [ ] Cascades follow lifecycle ownership only.
- [ ] Money uses BigDecimal/NUMERIC.
- [ ] Enums use STRING.
- [ ] Version field is mapped.
- [ ] Unique/FK/check constraints exist in migrations.

### Use cases

- [ ] Customer/Product are verified to exist and be active.
- [ ] Price is read from the server and snapshotted onto the line.
- [ ] Quantity must be positive.
- [ ] Order number is allocated separately from PK.
- [ ] Only draft orders can be edited/confirmed per domain rules.
- [ ] Transaction wraps the create-order use case.
- [ ] Concurrent updates have an optimistic/pessimistic policy.

### Performance and API

- [ ] Fetch plans are per use case.
- [ ] Entity graphs are not returned directly from REST.
- [ ] List endpoints use projection/pagination.
- [ ] SQL counts/N+1 are observed.
- [ ] Batch settings are benchmarked if bulk writes matter.
- [ ] OSIV is configured intentionally.

### Testing

- [ ] Persist/reload graph.
- [ ] Orphan removal.
- [ ] FK/unique/check constraints.
- [ ] Snapshot price after product price change.
- [ ] Optimistic locking.
- [ ] Schema validation.
- [ ] HTTP integration test with OSIV disabled.
- [ ] Test with production-like DBMS/driver.

## 29. Conclusion

The customer–order–order-line–product model is a solid practice foundation for initializing Hibernate properly:

- `Customer` stores buyer information.
- `Product` stores catalog data and the current price.
- `PurchaseOrder` belongs to a customer and manages order status.
- `OrderLine` is an association entity between order and product, storing quantity, unit price, and product snapshots.

Key technical points:

1. **Model relationships before mapping.** Order–Product needs `OrderLine` because the relationship has business attributes.
2. **Identify the owning side.** `OrderLine.order` and `OrderLine.product` hold foreign keys; `PurchaseOrder.lines` is the inverse collection.
3. **Cascade by ownership.** Order can cascade to lines; do not cascade remove from order/line to Customer/Product.
4. **Use an appropriate identifier strategy.** Sequence allocation can support insert batching; physical sequence increment must be compatible with the optimizer.
5. **Use BigDecimal for money, EnumType.STRING for status, and @Version for concurrent updates.**
6. **Keep transactions at the service use case.** Load Customer/Product, validate business rules, snapshot prices, and persist the order in the same unit of work.
7. **Choose fetch plans by API.** DTOs/projections prevent responses from triggering lazy SQL outside a transaction.
8. **Manage schema with migrations.** Hibernate validates mappings; the migration tool applies versioned DDL changes.
9. **Test on a real database/driver.** Mappings, sequences, batching, constraints, and locking depend on the DBMS.
10. **Extend according to domain lifecycles.** Payments, inventory, returns, address snapshots, and auditing should have separate models when business rules require them.

Once the basic model is complete, run an end-to-end use case: create Customer/Product, create a PurchaseOrder with multiple OrderLines, flush/commit, reload via a DTO query, and verify that snapshot prices remain unchanged after Product prices change. That is the practical test showing mappings, transactions, and the domain model are working together properly.

### Official References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/) — entity mapping, identifiers, associations, fetching, transactions, and batching.
- [Hibernate ORM 6.6 Introduction](https://docs.hibernate.org/orm/6.6/introduction/html_single/) — bootstrap, SessionFactory, and Session.
- [Hibernate ORM Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/) — Hibernate 6.6 APIs and annotations.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycle, relationship mapping, cascade, persistence context, and transaction semantics.
- [Spring Boot Reference — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource, JPA, Hibernate properties, and transaction integration.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repositories, query methods, projections, and EntityGraph.
- [Jakarta Bean Validation](https://jakarta.ee/specifications/bean-validation/) — validation constraints on requests/entities.
- [Flyway Documentation](https://documentation.red-gate.com/flyway) — versioned schema migrations.
- [PostgreSQL Documentation — Numeric Types](https://www.postgresql.org/docs/current/datatype-numeric.html) — NUMERIC/DECIMAL for exact numeric data.
- [PostgreSQL Documentation — Sequence Manipulation Functions](https://www.postgresql.org/docs/current/functions-sequence.html) — sequence values and gaps.

APIs, defaults, and SQL generation can vary by **Hibernate ORM, Jakarta Persistence, Spring Boot, JDBC driver, and DBMS versions**. Cross-check your project's exact release, run migrations on the target database, and verify SQL/constraints with integration tests before deployment.
