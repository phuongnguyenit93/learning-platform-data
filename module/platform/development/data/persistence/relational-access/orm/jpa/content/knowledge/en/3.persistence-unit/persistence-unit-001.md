# Designing a Persistence Unit for a Data Model

A Java application using JPA needs a place to specify **which entities belong to the same management scope**, **which provider executes the mapping**, **where data connections are obtained from**, and **how transactions are managed**. That logical configuration set is called a **persistence unit**.

This lesson designs a complete persistence unit for a simple ordering model, from business boundaries, entity relationships, and table structure to `persistence.xml` configuration, `EntityManagerFactory` initialization, transaction execution, and decisions when integrating into a Spring application.

## 1. What Is a Persistence Unit?

In Jakarta Persistence (still commonly called JPA), a **persistence unit** is a set of classes that can be managed under the persistence model along with the associated configuration for the provider to create an `EntityManagerFactory`. Each persistence unit is identified by a name, such as `shopPU`.

You can visualize the relationship as follows:

~~~text
A Java application
    |
    +-- Persistence unit: shopPU
           |
           +-- Entity: Customer
           +-- Entity: Product
           +-- Entity: PurchaseOrder
           +-- Entity: OrderLine
           |
           +-- JPA provider: Hibernate ORM
           +-- Database / DataSource configuration
           +-- Transaction type: RESOURCE_LOCAL or JTA
           |
           +-- EntityManagerFactory (shared)
                  |
                  +-- EntityManager #1 -> persistence context #1
                  +-- EntityManager #2 -> persistence context #2
                  +-- ...
~~~

Four easily confused concepts have distinct responsibilities:

| Concept | Responsibility |
|---|---|
| **Persistence unit** | Defines the set of managed entities and unified persistence configuration |
| **EntityManagerFactory** | Created for a persistence unit; relatively expensive to initialize, can be shared across multiple threads |
| **EntityManager** | Entry point for `find`, `persist`, `remove`, creating queries; **must not be shared concurrently across multiple threads** |
| **Persistence context** | Tracks the set of managed entities, object identity, and changes that need to be synchronized within its scope |

A persistence unit **is not synonymous with a single table**: a unit typically manages multiple related entities. Nor does it **necessarily correspond to a single physical database**; the configuration can point to an appropriate schema or data source. Conversely, declaring multiple persistence units does not automatically create a unified transaction or JPA relationships across those units.

### Expected Design Outcomes

Once the design is complete, you should be able to answer:

1. What is the business problem, and which entities belong to the same persistence unit?
2. How are one-to-many, many-to-one relationships, keys, and constraints represented?
3. Who manages transactions, which JPA provider is used, and how is the database connection configured?
4. When the application runs, which managed entities does a business operation create, and when is data persisted?
5. If the model changes, how are migrations and persistence context scope managed?

## 2. Sample Problem: Order Management

Suppose we need to build part of a sales system with the following requirements:

- A customer can place multiple orders.
- Each order belongs to exactly one customer.
- An order has multiple order lines; each line records a product, a quantity, and the **unit price at the time of ordering**.
- A product can appear in multiple orders.
- Product prices may change in the catalog, but the total amount of a placed order must be calculated from the prices captured on its order lines.
- In this example, customers and products already exist before an order is created; inventory, payment, and shipping features are out of scope.

From those requirements, we choose four entities:

| Java Entity | Database Table | Meaning | Core Attributes |
|---|---|---|---|
| `Customer` | `customers` | Purchasing customer | `id`, `email`, `fullName` |
| `Product` | `products` | Product catalog | `id`, `sku`, `name`, `unitPrice` |
| `PurchaseOrder` | `purchase_orders` | Purchase order details | `id`, `customer`, `orderedAt` |
| `OrderLine` | `order_lines` | A line item in an order | `id`, `order`, `product`, `quantity`, `unitPriceAtPurchase` |

We choose the name `PurchaseOrder` and table `purchase_orders` to avoid conflicts with the SQL keyword `ORDER`.

### 2.1. Data Relationships

~~~mermaid
erDiagram
    CUSTOMER ||--o{ PURCHASE_ORDER : "places"
    PURCHASE_ORDER ||--|{ ORDER_LINE : "contains"
    PRODUCT ||--o{ ORDER_LINE : "purchased-in"

    CUSTOMER {
        bigint id PK
        varchar email UK
        varchar full_name
    }
    PRODUCT {
        bigint id PK
        varchar sku UK
        varchar name
        decimal unit_price
    }
    PURCHASE_ORDER {
        bigint id PK
        bigint customer_id FK
        timestamp ordered_at
    }
    ORDER_LINE {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
        decimal unit_price_at_purchase
    }
~~~

At the business design level, each order is created with at least one order line. The diagram represents that constraint; enforcing the "at least one line" rule usually requires business logic or advanced constraints because an ordinary foreign key does not by itself guarantee that a parent table row has at least one child record.

Two relationships must be distinguished:

- `PurchaseOrder → OrderLine` is a **lifecycle ownership** relationship: an order line exists to describe a specific order. When a line is removed from an order, the corresponding row can be deleted outright.
- `OrderLine → Product` is a **reference** relationship: deleting an order line must not delete the product from the catalog.

This is an important basis for deciding cascade and orphan removal in the JPA mapping step.

### 2.2. Choosing Persistence Unit Boundaries

The four entities serve a single business flow: creating an order, reading an order, and viewing captured prices. We group them into **one persistence unit named `shopPU`** because:

- An order creation operation needs to access `Customer`, `Product`, `PurchaseOrder`, and `OrderLine` within the same transaction.
- The foreign-key relationships reside in the same relational database.
- The entities can be managed within the same persistence context, allowing the provider to maintain consistency of managed objects.
- The model is cohesive enough for unified schema deployment and evolution.

Do not create a separate persistence unit for each entity. If a billing system using a different database is later separated out, the decision to split persistence units must consider transaction boundaries, data ownership, and inter-system communication—not merely the desire to split Java packages.

## 3. Designing Entity Mappings

The example uses **Jakarta Persistence 3.x**, imports from `jakarta.persistence.*`, Java with `BigDecimal` and `Instant` support, and a JPA provider such as Hibernate ORM. Place the classes in package `com.example.shop.domain`.

### 3.1. Customer: Independent Entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 255)
    private String email;

    @Column(name = "full_name", nullable = false, length = 160)
    private String fullName;

    protected Customer() {
        // JPA requires a no-arg constructor (public or protected).
    }

    public Customer(String email, String fullName) {
        this.email = email;
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getFullName() {
        return fullName;
    }
}
~~~

Design decisions:

- `@Entity` identifies this as an entity managed by the provider.
- `@Table` sets the table name explicitly.
- `@Id` defines entity identity; `IDENTITY` requires the database's corresponding key-generation mechanism.
- Email has a uniqueness constraint at the mapping level; an **actual UNIQUE constraint** must be created in the schema to prevent duplicate data under concurrent transactions.

In this example, `Customer` does not need to hold a `List<PurchaseOrder>`. Declaring only a unidirectional relationship from order to customer is simpler when there is no need to navigate from a customer to their orders.

### 3.2. Product: Current Price in the Catalog

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 50)
    private String sku;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(name = "unit_price", nullable = false, precision = 12, scale = 2)
    private BigDecimal unitPrice;

    protected Product() {}

    public Product(String sku, String name, BigDecimal unitPrice) {
        this.sku = sku;
        this.name = name;
        this.unitPrice = unitPrice;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
~~~

Use `BigDecimal` and the SQL `NUMERIC/DECIMAL` type for money, avoiding the binary representation inaccuracies common with `float`/`double`. The model uses a single unified currency to keep the example concise; if multiple currencies are supported, a currency code and explicit rounding rules must be added.

Do not place a cascade from `OrderLine` to `Product`: a product is catalog data that exists independently of orders.

### 3.3. PurchaseOrder: Root Managing Order Lines

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "ordered_at", nullable = false)
    private Instant orderedAt;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer, Instant orderedAt) {
        this.customer = customer;
        this.orderedAt = orderedAt;
    }

    public void addLine(Product product, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        OrderLine line = new OrderLine(
            this,
            product,
            quantity,
            product.getUnitPrice()
        );
        lines.add(line);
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
~~~

Meaning of the relationship annotations:

- `@ManyToOne` indicates many orders reference one customer.
- `@JoinColumn(name = "customer_id")` maps the Java attribute to the foreign-key column.
- `@OneToMany(mappedBy = "order")` states that the `OrderLine.order` side owns the foreign-key column; the `PurchaseOrder.lines` side is the inverse side of the relationship.
- `cascade = CascadeType.ALL` allows persistence/lifecycle operations from the order to propagate to its **order lines**. In a concrete application, you can restrict the cascade to only the operations needed.
- `orphanRemoval = true` allows deleting a child entity when it is removed from the owning relationship. The example only provides adding a line; if a remove-line operation is added, both sides of the relationship must be kept synchronized.

Use `FetchType.LAZY` for the many-to-one relationship to avoid loading the customer unnecessarily when reading an order. In JPA, lazy loading on a single-valued association is a hint depending on provider capabilities; actual behavior should be verified.

In this model, `PurchaseOrder` manages the collection of `OrderLine` as an aggregate at the business layer. The aggregate concept belongs to domain design; JPA annotations only provide the mechanisms to represent relationships and lifecycles.

### 3.4. OrderLine: Child Entity with Captured Price

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;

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

    @Column(
        name = "unit_price_at_purchase",
        nullable = false,
        precision = 12,
        scale = 2
    )
    private BigDecimal unitPriceAtPurchase;

    protected OrderLine() {}

    OrderLine(
        PurchaseOrder order,
        Product product,
        int quantity,
        BigDecimal unitPriceAtPurchase
    ) {
        this.order = order;
        this.product = product;
        this.quantity = quantity;
        this.unitPriceAtPurchase = unitPriceAtPurchase;
    }

    public BigDecimal lineTotal() {
        return unitPriceAtPurchase.multiply(BigDecimal.valueOf(quantity));
    }

    public Product getProduct() {
        return product;
    }

    public int getQuantity() {
        return quantity;
    }
}
~~~

When an order line is added, `OrderLine` holds references to both the order and the product. **The `OrderLine.order` side is the owning side of the relationship in JPA**, because the `order_lines` table itself has the `order_id` column; adding the object to `PurchaseOrder.lines` while setting `order` keeps both sides consistent.

The purchase price is copied at the time the line is created. If the catalog price later changes from 100,000 to 120,000, the price on old orders does not automatically change along with it. This is a business decision independent of whether the order and product belong to the same persistence unit.

> The sample code focuses on JPA mapping and lifecycle. Real systems typically need to add input data validation, pricing/tax rules, concurrency handling, and decisions for when a customer or product is deactivated.

## 4. Designing the Physical Schema

Annotations describe the mapping between Java and the database; the actual schema needs compatible tables, keys, constraints, and indexes. The following example uses **PostgreSQL** and PostgreSQL's identity column syntax:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(160) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT ck_products_price_nonnegative CHECK (unit_price >= 0)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    ordered_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    unit_price_at_purchase NUMERIC(12, 2) NOT NULL,
    CONSTRAINT ck_order_lines_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_order_lines_price_nonnegative
        CHECK (unit_price_at_purchase >= 0)
);

CREATE INDEX idx_orders_customer ON purchase_orders(customer_id);
CREATE INDEX idx_lines_order ON order_lines(order_id);
CREATE INDEX idx_lines_product ON order_lines(product_id);
~~~

This design requires two levels of protection:

1. **In the domain/service**, do not create empty orders, negative quantities, or invalid prices. For example, `addLine` already rejects non-positive quantities.
2. **In the database**, `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` constraints protect data even when multiple programs write concurrently.

Not every database constraint can be expressed with standard JPA annotations. For example, `CHECK` constraints and indexes can be managed directly through migrations. Temporal columns such as `Instant` must be checked for compatibility across the provider, JDBC driver, and column type; with PostgreSQL, `TIMESTAMP WITH TIME ZONE` fits the need to store absolute points in time in this example.

**Deployment practice:** use Flyway, Liquibase, or an equivalent migration mechanism to apply versioned schemas. Avoid automatically updating tables from entities by default in production; a migration can be controlled, reviewed, and rolled back more clearly.

## 5. Creating a Persistence Unit with persistence.xml

For a Java SE application using JPA directly, you can place the configuration file at:

~~~text
shop-app/
├── src/main/java/
│   └── com/example/shop/
│       ├── domain/
│       │   ├── Customer.java
│       │   ├── Product.java
│       │   ├── PurchaseOrder.java
│       │   └── OrderLine.java
│       └── App.java
└── src/main/resources/
    └── META-INF/
        └── persistence.xml
~~~

When built, `META-INF/persistence.xml` must be on the **runtime classpath** for JPA to find the persistence unit.

### 5.1. Sample Configuration for Java SE and Hibernate

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="shopPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>com.example.shop.domain.Customer</class>
        <class>com.example.shop.domain.Product</class>
        <class>com.example.shop.domain.PurchaseOrder</class>
        <class>com.example.shop.domain.OrderLine</class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property
                name="jakarta.persistence.jdbc.driver"
                value="org.postgresql.Driver" />
            <property
                name="jakarta.persistence.jdbc.url"
                value="jdbc:postgresql://localhost:5432/shopdb" />
            <property
                name="jakarta.persistence.jdbc.user"
                value="shop_app" />

            <property name="hibernate.hbm2ddl.auto" value="validate" />
        </properties>
    </persistence-unit>
</persistence>
~~~

This configuration intentionally omits the password from XML: the application will retrieve it from an environment variable and pass it when creating the factory. For production, a connection-pooled `DataSource` and the runtime environment's secret manager are usually preferred.

| Configuration Element | Design Meaning |
|---|---|
| `name="shopPU"` | Unique identifier for Java code to select the persistence unit to initialize |
| `transaction-type="RESOURCE_LOCAL"` | Application manages transactions itself via `EntityTransaction` |
| `provider` | Specifies Hibernate as the executing JPA provider |
| `class` elements | Explicitly list the entities belonging to the persistence unit |
| `exclude-unlisted-classes=true` | Do not rely on automatic scanning of unlisted entities |
| `jakarta.persistence.jdbc.*` | Basic JDBC connection information |
| `hibernate.hbm2ddl.auto=validate` | **Hibernate-specific** option to validate the schema at startup without creating/updating tables |

For the example to run, dependencies compatible with the API generation in use must be declared—at minimum a **JPA provider (Hibernate ORM)** and the **PostgreSQL JDBC driver**. In Maven/Gradle, versions should be managed via appropriate dependency management or a BOM; if using Jakarta Persistence 3.x, avoid accidentally mixing libraries that use the old `javax.persistence.*`.

**Do not infer that `persistence.xml` is always mandatory**: in Spring Boot, the persistence unit and `EntityManagerFactory` are usually auto-configured by Spring Boot from the datasource, entity scanning, and properties. This section deliberately uses XML to show everything a persistence unit contains.

### 5.2. RESOURCE_LOCAL or JTA?

In this Java SE example, `RESOURCE_LOCAL` is chosen because order operations occur against a single relational data source and the application controls transactions itself:

~~~text
EntityManager.getTransaction()
        |
       begin
        |
   persist / query
        |
  commit / rollback
~~~

When running in a container or an environment with a JTA-supporting transaction manager, the persistence unit can use `transaction-type="JTA"` and an environment-provided `jta-data-source`. In that case, the transaction manager controls transactions; do not write `em.getTransaction().begin()` as in the `RESOURCE_LOCAL` example.

| Aspect | RESOURCE_LOCAL | JTA |
|---|---|---|
| Who controls the transaction? | Application/JPA via `EntityTransaction` | Environment's transaction manager |
| Typical data source | One DB and one transaction at a time | Managed data source, can participate in distributed transactions if configured to support them |
| How to begin/commit | `begin()`/`commit()` | Framework/container transaction management mechanism |
| Suitable for this article? | Yes, for simple Java SE execution | Only when appropriate JTA infrastructure is present |

**JTA does not automatically guarantee that any two systems will commit together.** Distributed transactions require resource participation and corresponding transaction manager configuration. For services with separate databases communicating over a network, patterns like outbox, saga, or other consistency models often need to be considered instead of assuming JPA solves it automatically.

## 6. Initializing EntityManagerFactory and Executing a Transaction

### 6.1. Creating the Factory for the Right Persistence Unit

In a Java SE application, the factory can be initialized as follows:

~~~java
package com.example.shop;

import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.util.Map;
import java.util.Objects;

public final class App {
    public static void main(String[] args) {
        String password = Objects.requireNonNull(
            System.getenv("SHOP_DB_PASSWORD"),
            "SHOP_DB_PASSWORD environment variable must be set"
        );

        EntityManagerFactory emf = Persistence.createEntityManagerFactory(
            "shopPU",
            Map.of("jakarta.persistence.jdbc.password", password)
        );

        try {
            Long orderId = new OrderService(emf).placeOrder(1L, 10L, 2);
            System.out.println("Created order #" + orderId);
        } finally {
            emf.close();
        }
    }
}
~~~

The name `shopPU` in the factory call **must match** the `name` attribute in XML. Create one `EntityManagerFactory` for the persistence unit when the application starts and close it when the application stops; do not create a new factory for every request.

The code assumes the database already has a customer `id = 1` and a product `id = 10`. These IDs are for the example only, not built-in values present in every database.

### 6.2. Writing the Place-Order Use Case

~~~java
package com.example.shop;

import com.example.shop.domain.Customer;
import com.example.shop.domain.Product;
import com.example.shop.domain.PurchaseOrder;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import java.time.Instant;

public class OrderService {
    private final EntityManagerFactory emf;

    public OrderService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long placeOrder(
        Long customerId,
        Long productId,
        int quantity
    ) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Customer customer = em.find(Customer.class, customerId);
            Product product = em.find(Product.class, productId);

            if (customer == null || product == null) {
                throw new IllegalArgumentException(
                    "Customer or product not found"
                );
            }

            PurchaseOrder order = new PurchaseOrder(
                customer,
                Instant.now()
            );
            order.addLine(product, quantity);

            em.persist(order); // Cascades PERSIST down to OrderLine items.
            tx.commit();

            return order.getId();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

Step-by-step analysis of how data changes:

1. `createEntityManager()` creates a working context; `begin()` opens a transaction.
2. `em.find(Customer.class, ...)` and `em.find(Product.class, ...)` look up the entities. If they exist, they become managed in `em`'s persistence context.
3. `new PurchaseOrder(...)` and `new OrderLine(...)` are initially just new Java objects.
4. `em.persist(order)` requests management of the new order; cascade `PERSIST` pulls the order lines into the context. The relationships to `Customer` and `Product` are only referenced, not cascade-persisted.
5. The provider synchronizes new entities into `INSERT` statements. The exact moment SQL executes may be before commit, especially with `GenerationType.IDENTITY` when retrieving the generated ID is needed.
6. `tx.commit()` commits the transaction. If an operation fails, `rollback()` discards changes belonging to that transaction.
7. `em.close()` releases the context; `EntityManagerFactory` remains usable for subsequent calls.

**Do not use the same `EntityManager` concurrently across multiple requests/threads.** The factory can be shared; each transaction or unit of work should have an appropriate `EntityManager` scope. Entities that become detached after the context closes are no longer automatically tracked for changes by the old context.

### 6.3. When Is Data Written?

Distinguish three milestones:

- **`persist()`**: transitions a new entity into the managed state and schedules an insert operation, with exceptions where SQL may execute early.
- **`flush()`**: synchronizes the persistence context state to SQL; **does not mean** the transaction has committed.
- **`commit()`**: confirms the transaction after the required operations complete; errors may lead to a rollback.

If using `IDENTITY` keys, the provider may insert rows early to obtain the database-generated key. Do not assume all `INSERT` statements appear only at the `tx.commit()` line.

## 7. Reading Data and Designing a Fetch Strategy

A persistence unit helps the provider know how to manage relationships, but **does not guarantee that data loading is always optimal**.

For example, reading just the order information:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
~~~

Because `PurchaseOrder.customer` is declared `LAZY` and `PurchaseOrder.lines` is a to-many relationship, accessing the customer or order lines may trigger follow-up queries. With Hibernate, accessing a lazy relationship after `EntityManager` closes can cause `LazyInitializationException`.

If an order detail screen needs customer information and all order lines, you can proactively fetch them inside the transaction:

~~~java
PurchaseOrder order = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        JOIN FETCH o.customer
        LEFT JOIN FETCH o.lines
        WHERE o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", orderId)
    .getResultStream()
    .findFirst()
    .orElseThrow(() ->
        new IllegalArgumentException("Order not found")
    );
~~~

Here JPQL uses **Java entity names**, not the `purchase_orders` table name. `JOIN FETCH` and `LEFT JOIN FETCH` request loading the relationships immediately in the query. Each line's product may still require a separate query when accessed because `OrderLine.product` is `LAZY`; if product details are needed, an appropriate query/projection must be designed.

Do not mechanically apply collection fetch joins to paginated order list views: the SQL result set can experience row multiplication, leading to inefficient pagination or provider-dependent behavior. For large list APIs, projections/DTOs or multi-step queries are usually easier to control.

### 7.1. Transactions, Entity Identity, and Dirty Checking

Within the same persistence context, if two `find` calls with the same entity key return a managed record, JPA guarantees entity identity consistency within that context. This prevents relationship handling from creating multiple distinct managed copies for the same ID.

If attributes on a managed entity are modified inside a transaction, the provider tracks and synchronizes the corresponding changes on flush (*dirty checking*). However, once an object is detached, Java changes do not automatically turn into SQL; you must reload the managed entity or handle `merge` intentionally.

### 7.2. Concurrency

When multiple requests can modify the same record, consider **optimistic locking** with `@Version` or another locking mechanism. For example, a product entity with an inventory count will need stricter concurrent update rules than read-only catalog data.

This lesson's example **does not** model inventory deduction, so it makes no claim that a single persistence unit alone handles every race condition. A persistence unit groups persistence configuration; business constraints and concurrency strategies still must be designed separately.

## 8. Organizing the Persistence Unit in a Spring Boot Application

In Spring Boot, the common approach is to declare a datasource and let the framework create the `EntityManagerFactory`, persistence unit, and appropriate transaction manager. With Hibernate as the provider, you can configure:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shopdb
    username: ${SHOP_DB_USER}
    password: ${SHOP_DB_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Entities still use JPA annotations as shown above. When placed in packages scanned by Spring Boot, the application usually does not need an extra `META-INF/persistence.xml`. If entities are in another package, entity scanning (such as `@EntityScan`) must be configured. This is an **alternative configuration approach** to the Java SE example in sections 5–6; do not blindly copy both configurations into one application without understanding how the factory is created.

With Spring Data JPA, you can declare:

~~~java
package com.example.shop.repository;

import com.example.shop.domain.PurchaseOrder;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
~~~

Or if you want to use `EntityManager` directly while still letting Spring manage transactions:

~~~java
@Service
public class SpringOrderService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long placeOrder(Long customerId, Long productId, int quantity) {
        Customer customer = em.find(Customer.class, customerId);
        Product product = em.find(Product.class, productId);

        if (customer == null || product == null) {
            throw new IllegalArgumentException("Missing reference data");
        }

        PurchaseOrder order = new PurchaseOrder(customer, Instant.now());
        order.addLine(product, quantity);
        em.persist(order);
        return order.getId();
    }
}
~~~

The Spring example above assumes the relevant types are imported and uses Spring's `@Service`, Jakarta Persistence's `@PersistenceContext`, and Spring's `@Transactional`. Transactions are opened/committed by Spring via a proxy calling the service, so **do not manually call `em.getTransaction()`** inside this method. Calls must go through the Spring bean properly so transaction advice is applied.

Regardless of the configuration approach, the model remains:

~~~text
Business service
    |
    +-- EntityManager (JPA API) or Repository (Spring Data JPA)
          |
          +-- EntityManagerFactory / Persistence unit
                |
                +-- Provider: Hibernate
                      |
                      +-- JDBC -> PostgreSQL
~~~

In a Spring application with multiple datasources or multiple persistence units, you must explicitly declare which entity packages, factory, transaction manager, and repositories belong to which unit. Do not assume that `@Transactional` automatically combines transactions across all databases.

## 9. When Do You Need One or Multiple Persistence Units?

**One persistence unit** is usually appropriate when entities share the same provider/persistence configuration, a single transaction boundary, and one relational data source—for example, `Customer`, `PurchaseOrder`, `OrderLine`, and `Product` in this article.

**Multiple persistence units** may make sense when:

- The application genuinely uses two databases with independent connection details and operational lifecycles, such as `salesPU` and `reportingPU`.
- Two groups of entities require different provider settings or access permissions.
- A legacy system needs to separate persistence contexts across modules during a transition phase.

However, note the following:

| Choice | Consequence |
|---|---|
| One persistence unit with many entities | Easy JPA relationship navigation; entities managed in the same context/transaction when using the same `EntityManager` |
| Two persistence units on two datasources | Each unit has its own factory/context; cannot create direct cross-unit JPA relationships |
| Two persistence units on the same database | Still two independent entity management scopes; sharing a DB does not merge their contexts |
| Transaction needing to update multiple data sources | Requires a dedicated transaction and consistency strategy; JTA is only feasible when all infrastructure properly participates |

When splitting persistence units, avoid placing the same entity type in multiple contexts and assuming objects with the same identity will be one unified Java object. Each persistence context manages identity and changes within its own scope.

## 10. Common Design Mistakes and How to Recognize Them

### 10.1. Persistence Unit Not Found

Symptom: the provider cannot find `shopPU` when calling `Persistence.createEntityManagerFactory("shopPU")`.

Causes to check:

- Name does not match `persistence-unit name="shopPU"`.
- `META-INF/persistence.xml` is not placed on the runtime classpath.
- Missing JPA provider or incompatible API and provider versions.
- Invalid XML namespace/version/schema.

### 10.2. "Not a managed type" or "Unknown entity"

Usually occurs when a class is used in a repository/query but is not part of the entity set managed by the factory. Check `@Entity`, the `<class>` list, `exclude-unlisted-classes`, and entity scanning configuration.

**Being in the same Java package does not mean automatic discovery** if the persistence unit enables explicit listing and excludes unlisted classes.

### 10.3. Duplication or Desynchronization of Bidirectional Relationships

If you only modify `order.getLines()` and forget to set `line.order`, the side owning the foreign key is not updated as intended. Use a domain method such as `addLine(...)` to update both the collection and the `order` field. Do not put `CascadeType.REMOVE` from `OrderLine` to `Product`, because deleting an order line must not remove catalog data.

### 10.4. Missing Transaction or Misusing EntityManager

In a Java SE application with `RESOURCE_LOCAL`, write operations require an active transaction. `TransactionRequiredException` can occur when calling an operation that requires a transaction while none is active. Sharing one `EntityManager` across multiple requests can also cause state corruption and thread-safety issues.

### 10.5. Incompatible Schema Configuration

`@GeneratedValue(strategy = IDENTITY)` must match how the database generates keys. `BigDecimal`/`NUMERIC` types need synchronized precision and scale. `Instant` and timestamp columns need consistent timezone handling. Schema validation failures at startup may indicate unapplied migrations or mismatched mapping/schema.

### 10.6. LAZY Relationships Accessed Too Late

Once `EntityManager` is closed, opening an unloaded lazy relationship may fail. Avoid returning entities directly to external layers and relying on a JSON serializer to load every association. Proactively choose a fetch plan and map to a DTO inside the transaction.

### 10.7. Too Many SQL Queries Executed from a Single Repository Call

One JPA statement does not equal one SQL statement. For example, fetching 100 orders and then accessing each order's lines one by one can trigger N+1 queries. Inspect SQL logs, execution plans, and DB round-trip counts before choosing fetch joins, entity graphs, batch fetching, or DTOs.

## 11. Workflow for Designing a New Persistence Unit

You can apply the following workflow to a real-world project:

1. **Identify use cases and transaction boundaries.** Which pieces of information must be read/written together? For example, placing an order requires customer, product, order, and order lines.
2. **Choose entity model boundaries.** Determine which entities have independent lifecycles, which depend on a parent entity, and which are purely references.
3. **Draw the relational schema.** Define primary keys, foreign keys, unique, nullable, monetary/temporal types, indexes, and business constraints.
4. **Apply JPA mappings.** Choose `@Entity`, `@Id`, `@ManyToOne`, `@OneToMany`, `mappedBy`, `cascade`, `orphanRemoval`, and intentional fetch strategies.
5. **Choose persistence unit configuration.** Name the unit, select the provider, list/scan entities, choose the DataSource, and decide between `RESOURCE_LOCAL` and `JTA` based on the runtime environment.
6. **Implement schema migrations.** Ensure the actual database matches the mapping without relying on uncontrolled schema auto-updates.
7. **Design context and transaction scope.** Use a long-lived factory, unit-of-work-scoped contexts, and explicit commit/rollback.
8. **Design data reads.** For each use case, choose the appropriate fetch plan, DTO/projection, and pagination limits.
9. **Prepare for change.** Plan versioning/migrations, concurrency handling, query logging, and splitting persistence units if data boundaries truly change.

### Extended Exercises

With the model above, try adding three requirements:

- **One order with multiple products:** call `PurchaseOrder.addLine(...)` multiple times, then observe how `cascade` saves the order lines within the same transaction.
- **Fetch a customer's order history:** write a JPQL query for `PurchaseOrder` by `customer.id`, ordered by `orderedAt` with pagination; you do not have to add `List<PurchaseOrder>` to the customer entity.
- **Placed orders must not change price:** continue storing `unitPriceAtPurchase`, while deciding in the domain how line edits, order cancellations, discounts, or promo codes work without relying on `Product`'s current price.

A good persistence unit is a configuration boundary aligned with the **actual data model and transactions**: it groups entities that must be managed consistently by the provider, specifies connections/transactions clearly, and lets Java code work through `EntityManager` or repositories while preserving database constraints.
