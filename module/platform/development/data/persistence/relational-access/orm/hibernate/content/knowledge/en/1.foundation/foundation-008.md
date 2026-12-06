# Learning Path for Hibernate ORM Through a Customer, Order, Order Item, and Product Example

## 1. Goals and learning approach

In this guide, we gradually build a small order management system to learn **Hibernate ORM** in the exact order that issues arise in real-world applications. Rather than studying annotations in isolation, we follow one end-to-end business flow: a customer selects products, the system persists the order along with its line items, queries back the order details, and handles updates safely.

Upon completing this learning path, you will be able to:

- Distinguish the relational model in a database from the Java object model, and understand how Hibernate converts between them.
- Map `Customer` → `PurchaseOrder` → `OrderItem` → `Product` relationships using Jakarta Persistence (JPA) with Hibernate as the ORM provider.
- Create an order inside a transaction, understanding the persistence context, entity states, dirty checking, and when SQL actually executes.
- Write JPQL queries, handle lazy loading, avoid N+1 problems, and paginate effectively.
- Handle concurrent updates, preserve price history, organize migrations, and test business logic with a real database.

**Recommended background:** Java 17 or higher, classes/records/collections, basic SQL (`SELECT`, `JOIN`, `INSERT`, primary/foreign keys), Gradle or Maven. Examples use **Spring Boot + Spring Data JPA + Hibernate**, though the concepts of entities, `EntityManager`, transactions, JPQL, and fetch strategies still apply when using Hibernate directly. Code snippets use `jakarta.persistence.*` (not the legacy `javax.persistence.*` package).

> Convention: `PurchaseOrder` represents an **order**; we avoid naming the entity `Order` to prevent confusion with the SQL keyword `ORDER`. `OrderItem` represents a **line item**, meaning one product with its quantity and unit price at the time of ordering.

## 2. One end-to-end business case: placing an order

Suppose customer **An** (`an@example.com`) selects two products:

| Product | SKU | Current price | Order quantity | Line total |
|---|---|---:|---:|---:|
| Mechanical keyboard | `KB-01` | 250,000 đ | 2 | 500,000 đ |
| Wireless mouse | `MS-02` | 120,000 đ | 1 | 120,000 đ |
| **Order total** | | | | **620,000 đ** |

We need to store four kinds of data:

1. **Customer:** customer details, such as full name and email.
2. **Product:** product catalog, SKU, name, current selling price, and stock quantity.
3. **PurchaseOrder:** an order placed by a customer, placement timestamp, and order status.
4. **OrderItem:** a line belonging to an order, referencing the product, quantity, and **unit price locked at order time**.

### Relationships between tables

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_ORDERS : places
    CUSTOMER_ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in

    CUSTOMERS {
        bigint id PK
        varchar full_name
        varchar email UK
    }
    PRODUCTS {
        bigint id PK
        varchar sku UK
        varchar name
        decimal unit_price
        int stock_quantity
        bigint version
    }
    CUSTOMER_ORDERS {
        bigint id PK
        bigint customer_id FK
        timestamp placed_at
        varchar status
        bigint version
    }
    ORDER_ITEMS {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
```

Key points to understand before writing code:

- One customer can place many orders (`1-N`); each order belongs to exactly one customer (`N-1`). You may map only `PurchaseOrder.customer` if `Customer.orders` is not needed.
- One order has many line items (`1-N`); each item references exactly one product (`N-1`). One product can appear across many different orders.
- `order_items.unit_price` is the **historical price of the line item**. Do not compute order totals from `products.unit_price`, because catalog prices can change after an order is placed.
- `ORDER_ITEMS` is not merely a many-to-many join table: it is an **independent entity with business attributes** (`quantity`, `unit_price`). Therefore, do not use `@ManyToMany` directly between order and product.
- Deleting a draft order may delete its line items; **never** cascade deletes to customers or products simply because an order references them.

Set initial business invariants: email and SKU are unique; line-item quantity is greater than 0; price and stock are non-negative; a draft order must have at least one line item when saved; in this example, a product appears **at most once** per order (to buy more, increase `quantity`).

## 3. Learning roadmap

| Stage | Core concepts | Target hands-on outcome |
|---|---|---|
| 0. Reading the data model | PK, FK, `JOIN`, normalization, data constraints | Draw ERD and write SQL fetching order details |
| 1. Entity mapping | `@Entity`, `@Id`, `@ManyToOne`, `@OneToMany`, owning side | Persist customers, products, orders, and line items |
| 2. Entity lifecycle | `persist`, `find`, managed/detached, flush, dirty checking | Explain why modifying an entity inside a transaction changes the DB |
| 3. Business layer | `@Transactional`, cascade, validation, aggregate | Create a multi-line order atomically (all or nothing) |
| 4. Efficient data reading | LAZY, JOIN FETCH, N+1, DTO, pagination | Return order details and order lists without over-fetching |
| 5. Querying | JPQL, derived queries, projections, aggregates | Filter orders by customer, date, status and aggregate revenue |
| 6. Concurrency correctness | `@Version`, locking, isolation, inventory | Prevent overselling and detect concurrent overwrites |
| 7. Operations and testing | migrations, indexes, constraints, integration tests | Run tests with a real DB and control schema on deployment |

You can complete stages 1–3 before building any REST API. REST is merely one way to feed requests into the system; transactions, entities, and queries are the core of learning Hibernate.

## 4. Stage 0 — Understand SQL before learning mapping

A minimal relational schema (PostgreSQL example) can start as follows:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE customer_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    placed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES customer_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT uq_order_product UNIQUE (order_id, product_id)
);

CREATE INDEX idx_orders_customer_date
    ON customer_orders(customer_id, placed_at);
CREATE INDEX idx_order_items_order ON order_items(order_id);
```

If you let Hibernate auto-generate the schema in the practice environment (below), **do not also run** this DDL script on the same database; the two table-creation approaches serve different stages. At deployment time, use migrations (Flyway/Liquibase) and configure Hibernate to validate the schema.

Write a SQL query by hand before writing JPQL:

```sql
SELECT o.id AS order_id,
       c.full_name AS customer_name,
       p.sku, p.name AS product_name,
       i.quantity, i.unit_price,
       i.quantity * i.unit_price AS line_total
FROM customer_orders o
JOIN customers c ON c.id = o.customer_id
JOIN order_items i ON i.order_id = o.id
JOIN products p ON p.id = i.product_id
WHERE o.id = :order_id
ORDER BY i.id;
```

This query returns **multiple SQL rows for one order**. That is an important difference: Hibernate must assemble those relational rows to reconstruct a single `PurchaseOrder` object containing multiple `OrderItem` objects.

## 5. Stage 1 — Project setup and mapping four entities

### 5.1. Practice environment

In a Spring Boot project with suitable plugin/dependency management, include equivalent dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    runtimeOnly 'com.h2database:h2'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

For initial practice with in-memory H2, add `application.yml` configuration:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:orders;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: create-drop
    properties:
      hibernate:
        format_sql: true
logging:
  level:
    org.hibernate.SQL: DEBUG
```

`create-drop` is strictly for scratch/test data: the application creates and drops tables along its lifecycle. `open-in-view: false` helps catch lazy relationship accesses outside transactions. Switch to PostgreSQL and migrations when reaching stage 7.

### 5.2. `Customer` — customer

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(nullable = false, unique = true, length = 255)
    private String email;

    protected Customer() {} // JPA requires a no-arg constructor

    public Customer(String fullName, String email) {
        this.fullName = fullName;
        this.email = email;
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public String getEmail() { return email; }
}
```

`@Entity` tells JPA/Hibernate this is a managed object type; `@Id` designates identity; `@GeneratedValue(IDENTITY)` uses database-generated keys; `@Column` specifies column name and constraints. `unique = true` provides schema-generation metadata; **the database's UNIQUE constraint** is what actually prevents two transactions from storing duplicate emails.

### 5.3. `Product` — product catalog

```java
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

    @Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Version
    private long version;

    protected Product() {}

    public Product(String sku, String name, BigDecimal unitPrice, int stockQuantity) {
        if (unitPrice == null || unitPrice.signum() < 0 || stockQuantity < 0) {
            throw new IllegalArgumentException("Invalid price or stock");
        }
        this.sku = Objects.requireNonNull(sku);
        this.name = Objects.requireNonNull(name);
        this.unitPrice = unitPrice;
        this.stockQuantity = stockQuantity;
    }

    public void decreaseStock(int quantity) {
        if (quantity <= 0 || stockQuantity < quantity) {
            throw new IllegalStateException("Insufficient stock or invalid quantity");
        }
        stockQuantity -= quantity;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid new price");
        }
        unitPrice = newPrice;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getUnitPrice() { return unitPrice; }
    public int getStockQuantity() { return stockQuantity; }
}
```

For currency, use `BigDecimal` (assuming two stored decimal places here), never `double`, to avoid binary rounding errors. `@Version` will be used for optimistic locking in stage 6.

### 5.4. `PurchaseOrder` — root of the order aggregate

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "customer_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL, orphanRemoval = true)
    private List<OrderItem> items = new ArrayList<>();

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private OrderStatus status = OrderStatus.DRAFT;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer) {
        this.customer = Objects.requireNonNull(customer);
        this.placedAt = Instant.now();
    }

    public void addItem(Product product, int quantity) {
        Objects.requireNonNull(product);
        if (status != OrderStatus.DRAFT || quantity <= 0) {
            throw new IllegalArgumentException("Cannot add line item");
        }
        if (items.stream().anyMatch(item -> item.getProduct().getId().equals(product.getId()))) {
            throw new IllegalArgumentException("Product already in order");
        }
        items.add(new OrderItem(this, product, quantity, product.getUnitPrice()));
    }

    public BigDecimal getTotal() {
        return items.stream()
            .map(OrderItem::getLineTotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT || items.isEmpty()) {
            throw new IllegalStateException("Only draft orders with items can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public Instant getPlacedAt() { return placedAt; }
    public List<OrderItem> getItems() { return Collections.unmodifiableList(items); }
}
```

```java
public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}
```

Here `PurchaseOrder` is the **aggregate root** in the domain-design sense: the entry point coordinating `OrderItem`s. `mappedBy = "order"` indicates this `OneToMany` relationship is the **inverse side**; the foreign key `order_items.order_id` is managed by `OrderItem.order`. `cascade = ALL` and `orphanRemoval = true` are suitable only because line items belong to the order's lifecycle. Do not put `CascadeType.REMOVE` on `@ManyToOne Product` or `Customer`.

### 5.5. `OrderItem` — line item and locked-in price

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "order_items",
       uniqueConstraints = @UniqueConstraint(columnNames = {"order_id", "product_id"}))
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

    OrderItem(PurchaseOrder order, Product product, int quantity, BigDecimal unitPrice) {
        if (quantity <= 0 || unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid line item");
        }
        this.order = Objects.requireNonNull(order);
        this.product = Objects.requireNonNull(product);
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
    public BigDecimal getLineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

Each time `order.addItem(product, qty)` runs, we create **a price snapshot** from `product.getUnitPrice()`. Later calls to `product.changePrice(...)` do not alter the stored `OrderItem.unitPrice`. This is both accurate to business semantics and avoids querying historical price tables when rendering invoices.

**Try it now:** save one customer and two products, then create an order with two line items. Open the SQL log, identify the `INSERT` statements for `customer_orders` and `order_items`, and observe which foreign key columns carry the related record IDs.

## 6. Stage 2 — EntityManager, persistence context, and transactions

Hibernate tracks **managed** entities within a persistence context, typically scoped to a transaction. Visually:

```text
new Customer(...)                      -- transient: new Java object
entityManager.persist(customer)        -- managed: tracked by Hibernate
transaction commit / flush             -- SQL INSERT/UPDATE synced to DB
entityManager.clear()                  -- detached: no longer tracked
entityManager.find(Customer.class, id) -- managed again after query
```

Core operations:

| Operation | Behavior to observe |
|---|---|
| `persist(entity)` | Puts a new entity into the persistence context; may issue `INSERT` immediately if an ID is needed under the `IDENTITY` strategy. |
| `find(Entity.class, id)` | Retrieves an entity; may return an existing managed copy instead of querying the database. |
| Mutate a field on a managed entity | **Dirty checking** automatically detects and syncs changes on flush; calling `save` again is unnecessary. |
| `flush()` | Synchronizes pending changes into SQL within the transaction; **does not mean commit**. |
| `clear()` / closing the context | Entities become detached; modifying them no longer writes automatically to the database. |
| `merge(detached)` | Copies state into a returned managed entity; use the returned value rather than treating the detached instance as managed. |
| `remove(managed)` | Marks for deletion; SQL executes according to flush/transaction rules. |

Example using `EntityManager` directly:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerExampleService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createCustomer() {
        Customer customer = new Customer("An", "an@example.com");
        em.persist(customer);
        // With IDENTITY, Hibernate usually must INSERT early to get the id.
        return customer.getId();
    }

    @Transactional(readOnly = true)
    public String findCustomerName(Long id) {
        Customer customer = em.find(Customer.class, id);
        if (customer == null) throw new IllegalArgumentException("Customer does not exist");
        return customer.getFullName();
    }
}
```

`@Transactional` ensures operations share a transaction; runtime exceptions typically trigger rollback in Spring. Exact SQL timing can vary depending on ID generation strategy, flush mode, and queries. Avoid learning the rule "`save` = immediate SQL" because it is not generally true.

**Hands-on exercise:** retrieve the same `Customer` twice within one persistence context and compare object references; change a field via a business method and inspect the SQL at commit; then detach/clear the context and try modifying the detached instance to observe the difference.

## 7. Stage 3 — Repositories and atomic order creation

In Spring Data JPA, repositories reduce repetitive CRUD code, while **business rules and transactions belong in the service**.

### 7.1. Repositories

```java
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;

public interface CustomerRepository extends JpaRepository<Customer, Long> {
    Optional<Customer> findByEmail(String email);
}

public interface ProductRepository extends JpaRepository<Product, Long> {
    Optional<Product> findBySku(String sku);
}

public interface PurchaseOrderRepository extends JpaRepository<PurchaseOrder, Long> {
}
```

### 7.2. Inputs and order-creation service

```java
import java.util.List;

public record OrderLineInput(Long productId, int quantity) {}
public record CreateOrderInput(Long customerId, List<OrderLineInput> lines) {}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.HashSet;
import java.util.Set;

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
        if (input == null || input.lines() == null || input.lines().isEmpty()) {
            throw new IllegalArgumentException("Order must have at least one line item");
        }
        Customer customer = customers.findById(input.customerId())
            .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

        PurchaseOrder order = new PurchaseOrder(customer);
        Set<Long> usedProductIds = new HashSet<>();
        for (OrderLineInput line : input.lines()) {
            if (line == null || line.productId() == null || line.quantity() <= 0 ||
                !usedProductIds.add(line.productId())) {
                throw new IllegalArgumentException("Duplicate or invalid line item");
            }
            Product product = products.findById(line.productId())
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));
            order.addItem(product, line.quantity());
        }
        return orders.save(order).getId();
    }
}
```

When `orders.save(order)` persists `PurchaseOrder`, cascading saves the new `OrderItem`s. `Customer` and `Product` were queried inside the transaction and are referenced; **there is no need to cascade persist** them. If an invalid line raises a runtime exception, the transaction rolls back so no partial order with missing line items is left behind.

At this stage, `createDraft` **does not yet decrement inventory**. We separate draft creation from confirmation/stock deduction to focus on one concern at a time. The concurrency section in stage 6 will address two users buying the last remaining item simultaneously.

> Practical note: transactional services must be invoked through the Spring proxy, such as from a controller or another bean; calling a `@Transactional` method via `this.method()` inside the same bean generally does not trigger new transaction advice.

### 7.3. A scenario to verify atomicity

Send a request with two lines: the first has a valid `productId`, and the second has a nonexistent `productId`. The system must report an error, and order/item row counts in the DB must not increase. Then replace the second line with a valid ID: the system persists one order with two lines totaling 620,000 đ per the sample data.

**Key takeaway:** a transaction is not "wrapping every statement in `save`"; it defines the consistency scope of a use case. Java-side checks give friendly errors; database constraints remain the final line of defense under concurrent transactions.

## 8. Stage 4 — LAZY, N+1, JOIN FETCH, and DTOs

### 8.1. Why choose lazy?

`@ManyToOne` defaults to `EAGER` per the JPA specification; we **explicitly specified `fetch = LAZY`** on associations to customer, order, and product. `@OneToMany` defaults to `LAZY`, though you should still understand its read cost. With `open-in-view: false`, touching a lazy association after the transaction/persistence context closes throws `LazyInitializationException`.

N+1 example: fetching 100 orders and looping to call `order.getCustomer().getFullName()` or `order.getItems().size()`. Depending on the query and context, Hibernate may run one query for the list followed by many queries for the associations. Never switch all relationships to `EAGER` as a fix; that usually produces heavier, less predictable queries.

### 8.2. Fetching a single order's details with fetch join

Add to `PurchaseOrderRepository`:

```java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    select distinct o from PurchaseOrder o
    join fetch o.customer
    left join fetch o.items i
    left join fetch i.product
    where o.id = :id
    """)
Optional<PurchaseOrder> findDetailedById(@Param("id") Long id);
```

Here `JOIN FETCH` applies to **a single specific order**, so row multiplication across line items is acceptable. Hibernate reconstructs `PurchaseOrder` and its fetched associations inside the persistence context.

Create DTOs to return outside the persistence layer:

```java
import java.math.BigDecimal;
import java.util.List;

public record OrderItemView(String sku, String productName,
                            int quantity, BigDecimal unitPrice,
                            BigDecimal lineTotal) {}

public record OrderDetailView(Long orderId, String customerName,
                              String status, BigDecimal total,
                              List<OrderItemView> items) {}
```

```java
@Transactional(readOnly = true)
public OrderDetailView getDetail(Long orderId) {
    PurchaseOrder order = orders.findDetailedById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));

    var items = order.getItems().stream()
        .map(i -> new OrderItemView(
            i.getProduct().getSku(), i.getProduct().getName(),
            i.getQuantity(), i.getUnitPrice(), i.getLineTotal()))
        .toList();
    return new OrderDetailView(order.getId(),
        order.getCustomer().getFullName(), order.getStatus().name(),
        order.getTotal(), items);
}
```

Place `getDetail` in `OrderApplicationService`, where the `orders` field is already declared; this is an **additional method example**, not a standalone class. DTOs keep APIs from returning Hibernate proxies, prevent accidental full-graph serialization, and keep transactions in the service layer.

### 8.3. Paginating an order list

Do not blindly combine a collection `JOIN FETCH` (`o.items`) with `Pageable`: because the DB returns multiple rows per order, `LIMIT/OFFSET` no longer maps directly to the order count; Hibernate may have to paginate in memory or reject it depending on configuration.

For list screens, select only the columns actually needed:

```java
public record OrderListRow(Long id, String customerName,
                           OrderStatus status, java.time.Instant placedAt) {}
```

```java
@Query("""
    select new com.example.orders.OrderListRow(
        o.id, c.fullName, o.status, o.placedAt)
    from PurchaseOrder o join o.customer c
    where (:customerId is null or c.id = :customerId)
    """)
Page<OrderListRow> findList(@Param("customerId") Long customerId,
                            Pageable pageable);
```

Change `com.example.orders.OrderListRow` to the DTO's **actual package**; import `Page` and `Pageable` from `org.springframework.data.domain`. You can add a `Sort` by `placedAt` then `id` for stable ordering. If a list screen needs line items for multiple orders, consider a two-step flow: fetch one page of order IDs, then fetch orders for those IDs and restore page order.

**Hands-on exercise:** turn on SQL logging, compare query counts when calling `findById` and reading items outside the transaction, when using `findDetailedById`, and when querying the DTO list. Record **SQL statement counts and row counts**, rather than drawing conclusions solely from the number of Java objects returned.

## 9. Stage 5 — JPQL and business queries

JPQL uses **Java entity and property names**, unlike SQL which uses table/column names. Example:

```java
@Query("""
    select o from PurchaseOrder o
    where o.customer.id = :customerId
      and o.status = :status
      and o.placedAt >= :fromTime
      and o.placedAt < :toTime
    order by o.placedAt desc, o.id desc
    """)
List<PurchaseOrder> findOrders(Long customerId, OrderStatus status,
                               java.time.Instant fromTime,
                               java.time.Instant toTime);
```

For a revenue report from confirmed orders, we can run a scalar aggregate query:

```java
@Query("""
    select sum(i.quantity * i.unitPrice)
    from OrderItem i
    where i.order.status = :status
      and i.order.placedAt >= :fromTime
      and i.order.placedAt < :toTime
    """)
BigDecimal sumRevenue(OrderStatus status,
                      java.time.Instant fromTime,
                      java.time.Instant toTime);
```

A sum query can return `null` when no rows match; the service should convert `null` to `BigDecimal.ZERO`. Define the business meaning clearly: "revenue" here is the **sum of line-item totals for CONFIRMED orders** within the order placement window; it does not account for discounts, shipping fees, refunds, or actual settlements. When the system adds those concepts, the query must evolve with the business model.

Progressive follow-up exercises:

- Find a customer by email and a product by SKU: understand `findBy...`, unique indexes, and query parameters.
- Filter orders by customer/status/time range, always using half-open intervals `[from, to)` to avoid boundary double-counting.
- Rank top-selling products using `group by i.product.id` and `sum(i.quantity)` over confirmed orders.
- Build a DTO containing only columns needed for export instead of loading the entire entity graph.
- Explain when to use JPQL, Criteria API/Specification for dynamic predicates, and native SQL for DB-specific cases.

## 10. Stage 6 — Inventory handling and concurrent updates

### 10.1. Why a transaction alone is not enough

Suppose a product has **1 unit** left. Two requests both read `stockQuantity = 1` and both see it can be bought. If they check in Java and both decrement and commit without a concurrency strategy, the outcome can violate expectations. You must combine transactions, constraints, and **locking/conflict detection**.

Two common techniques:

| Technique | How it works | Best fit |
|---|---|---|
| Optimistic locking (`@Version`) | `UPDATE` checks the version that was read; the first transaction to update causes the other to receive a conflict error. | Low contention, where users can be asked to retry. |
| Pessimistic locking (`PESSIMISTIC_WRITE`) | Locks the DB row on read so concurrent writers must wait or fail on timeout/DB rules. | High-contention resources such as scarce inventory. |

Both `Product` and `PurchaseOrder` already have `@Version`. If using optimistic locking, you must **handle conflicts** (return a business error or retry the entire transaction per policy) rather than silently swallowing exceptions. `@Version` detects concurrent updates on **the same updated entity**; it does not automatically lock every related row.

### 10.2. One way to confirm an order with inventory locking

Add a method to `ProductRepository`:

```java
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.Lock;

@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select p from Product p where p.id = :id")
Optional<Product> findByIdForUpdate(@Param("id") Long id);
```

Illustrative order confirmation method:

```java
@Transactional
public void confirmOrder(Long orderId) {
    PurchaseOrder order = orders.findDetailedById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));
    if (order.getStatus() != OrderStatus.DRAFT) {
        throw new IllegalStateException("Order already processed");
    }

    // Lock in ID order to reduce deadlock risk across different orders.
    var lines = order.getItems().stream()
        .sorted(java.util.Comparator.comparing(i -> i.getProduct().getId()))
        .toList();

    for (OrderItem line : lines) {
        Long productId = line.getProduct().getId();
        Product lockedProduct = products.findByIdForUpdate(productId)
            .orElseThrow(() -> new IllegalArgumentException("Product does not exist"));
        lockedProduct.decreaseStock(line.getQuantity());
    }
    order.confirm();
    // Dirty checking syncs stock, status, and version changes on flush/commit.
}
```

Place `confirmOrder` inside `OrderApplicationService`; `ProductRepository` above already has `@Param` imported from the query section. The example intentionally confirms **an existing draft order** and deducts stock only on the `DRAFT → CONFIRMED` transition. Calling the same operation again after confirmation must fail without deducting stock a second time.

Under stricter requirements (multiple requests concurrently confirming *the exact same order*), you must also lock or handle optimistic conflicts **on the `PurchaseOrder` row itself**. `@Version` helps detect conflicting writes at flush time, though errors may surface only at commit; callers must handle them. If implementing retries, retry the **entire transaction** and recheck order status rather than retrying only the stock decrement statement. Always test lock behavior on the target production DB (PostgreSQL/MySQL), as H2 does not faithfully represent every isolation/locking mechanism.

### 10.3. Follow-up rules

- For confirmed orders, whether cancelling restores stock depends on shipping status and return policy; never flip `status` and add stock back blindly.
- When updating a `Product` price, existing orders continue using the `OrderItem.unitPrice` locked at creation time.
- If confirmation also sends emails, charges payments, or calls external systems, the DB transaction **does not automatically roll back external systems**; study idempotency keys and the transactional outbox pattern.
- The DB constraint `stock_quantity >= 0` acts as an additional safety net; validation/locking in the service provides clean semantics and error messages.

**Concurrency exercise:** create a product with stock 1 and two draft orders each buying 1; use two independent transactions/threads to confirm both simultaneously. The right outcome is that at most one order succeeds and stock never goes negative. Then try two threads confirming **the same order** concurrently and verify stock is not deducted twice.

## 11. Stage 7 — Schema migrations, SQL observation, and testing

### 11.1. Never let Hibernate mutate the schema in production

In deployed applications, use Flyway/Liquibase to manage versioned SQL migrations, and configure Hibernate to **validate** that mappings match the schema:

```yaml
spring:
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
```

With PostgreSQL, add the driver and appropriate datasource, and run migrations creating `customers`, `products`, `customer_orders`, and `order_items` along with the unique/check/FK/index definitions described earlier. Tables holding live data require careful migration strategies when adding NOT NULL columns, changing enums, or altering foreign keys. Never rely on `ddl-auto: update` to manage long-term schema evolution.

### 11.2. Testing against business behavior

An integration test suite should prove:

| Scenario | Expected outcome |
|---|---|
| Create order with two products | One order + two lines; total based on locked-in prices is 620,000 đ. |
| One nonexistent line | Entire order creation rolls back. |
| Product price changes after order placement | Older order keeps old `unit_price`; new order uses new price. |
| Same product listed twice in one order | Reject with error or merge quantities per published rule; this example rejects. |
| Read order details with `open-in-view: false` | Service returns full DTO without relying on an open session in the controller. |
| Two orders competing for the last unit of stock | No overselling; failing request receives a clear outcome. |
| Two requests confirming the same order | Stock is not deducted twice; conflict is handled. |

You can start with `@SpringBootTest` + repository/service tests, then adopt **Testcontainers with PostgreSQL** for locking and SQL dialect tests. With `@Transactional` on a test method, beware that the test transaction can mask errors that appear only at commit time; use separate transactions when testing race conditions and actual rollbacks.

### 11.3. Reading execution plans when queries are slow

Follow optimization steps in order: inspect generated SQL → record query counts and returned row counts → identify indexes matching `WHERE/JOIN/ORDER BY` → measure execution plans (`EXPLAIN` or `EXPLAIN ANALYZE` on supported DBs). `JOIN FETCH`, batch fetching, DTO projections, or caching should only be chosen after understanding how data is accessed.

Hibernate provides a first-level cache tied to the persistence context. The second-level cache is optional and requires a provider/configuration plus an explicit invalidation strategy; do not turn it on as a default "cure for N+1."

## 12. Complete flow of a use case

```mermaid
flowchart TD
    A[Receive create order request] --> B[Validate input and find Customer]
    B --> C[Find each Product, lock in unitPrice]
    C --> D[Create PurchaseOrder and OrderItems]
    D --> E[Persist aggregate in transaction]
    E --> F[DB saves order and items or rolls back]
    F --> G[Read order with fetch join]
    G --> H[Map to DTO]
    H --> I[Return details to user]
    I --> J[User confirms order]
    J --> K[Lock Products to decrement stock]
    K --> L{Sufficient stock?}
    L -->|Yes| M[Decrement stock and update status]
    L -->|No| N[Rollback and report error]
    M --> O[Commit and update version]
```

Try explaining **each arrow** from three angles: which Java objects are created/modified, what the persistence context is tracking, and which SQL statements may be sent to the database.

## 13. Common errors and how to diagnose them

| Symptom | Common cause | Resolution |
|---|---|---|
| `LazyInitializationException` | Reading a LAZY association after the persistence context closed | Fetch what the use case needs in the service and return a DTO. |
| Updated `PurchaseOrder.items` but FK is wrong/null | Modified only the `mappedBy` side without setting `OrderItem.order` | Synchronize both sides via `order.addItem()`. |
| Deleting an order deletes products too | Cascade REMOVE in the wrong direction | Cascade only from order to line items, never to products/customers. |
| Unexpected surge of SQL statements | N+1 from accessing associations in a loop | Use fetch joins/entity graphs/DTOs tailored to each use case. |
| Old order total changes when product price rises | Using current `Product` price instead of line-item price | Store `OrderItem.unitPrice` as a snapshot. |
| Concurrent updates overwrite each other | Missing versioning/locking, flawed retry handling | `@Version` or row locks, managing retries at transaction boundaries. |
| Pagination slow or wrong counts | Fetch-joining a collection alongside `Pageable` | Use DTOs for list pages or two-step querying. |
| H2 tests pass but production fails | Differences in SQL dialect, constraints, concurrency | Use PostgreSQL Testcontainers for critical integration scenarios. |

## 14. Capstone practice exercise and completion criteria

Implement the following use cases in a single application: create customer, create product, change product price, create multi-line draft order, view order details, view paginated order list by customer, confirm order with stock deduction, and aggregate revenue of confirmed orders over a date range.

A complete solution should demonstrate **sound modeling and intentional data access**:

1. For customer An, keyboard 250,000 đ × 2 and mouse 120,000 đ × 1, the new order totals 620,000 đ; `OrderItem`s preserve their unit prices when `Product` prices change.
2. Placing a multi-line order either saves or rolls back completely; no half-saved orders exist.
3. The detail query reads customer, products, and line items completely inside the transaction; the DTO remains usable after the transaction ends.
4. The order list paginates by **orders**, not by duplicated rows caused by joining line items.
5. Order confirmation deducts stock exactly once; two transactions competing for the final unit of stock cannot both succeed.
6. The schema has proper PK/FK/UNIQUE/CHECK constraints and indexes; schema changes are managed via migrations.

**Learning sequence to keep in mind:** understand tables and foreign keys → map entities → understand the persistence context → define transaction boundaries → query the right data → optimize fetching → solve concurrency → test against the deployment DB. Following one customer–order–line-item–product dataset from start to finish shows that Hibernate is a tool for maintaining alignment between object state and relational data, while business correctness remains governed by model design, transactions, and data constraints.
