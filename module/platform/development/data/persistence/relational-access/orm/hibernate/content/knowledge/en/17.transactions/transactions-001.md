# Business Transaction, Hibernate Transaction, and Database Transaction

## 1. Three Concepts Commonly Called "Transaction"

In a Java application using Hibernate ORM, the term **transaction** can refer to three different scopes:

1. **Business transaction**: a goal meaningful to the user, such as "place an order and complete payment successfully." It is defined by business state, rules, and final outcomes.
2. **Hibernate/JPA layer transaction**: the operational scope in which an `EntityManager`/`Session` participates, where Hibernate tracks entities, performs dirty checking, flushes SQL statements, and coordinates commit/rollback via the transaction API.
3. **Database transaction**: the actual atomic unit executed by the database management system, including SQL, locks, isolation, commit, and rollback.

The three scopes are related, yet they **do not inherently coincide**. For instance, a workflow where a customer places an order, the system reserves inventory, collects payment through a payment gateway, and sends an email may span several seconds or minutes and involve multiple systems. We should not hold a single JDBC transaction open across that entire duration.

Conversely, a small business operation such as "change the shipping address of a draft order" can be executed within **one short DB transaction** through **a single @Transactional service method**.

~~~mermaid
flowchart TD
    B["Business transaction: place order through completion"] --> U1["Step 1: create order and reserve stock"]
    B --> U2["Step 2: request payment"]
    B --> U3["Step 3: receive result, confirm or cancel"]
    U1 --> H1["Hibernate/JPA transaction #1"]
    U3 --> H2["Hibernate/JPA transaction #2"]
    H1 --> DB1["Database transaction #1 - commit"]
    H2 --> DB2["Database transaction #2 - commit"]
    U2 --> X["Payment gateway - external system"]
~~~

**Key takeaway:** a business transaction may span multiple database transactions, multiple messages, and compensating steps. Hibernate cannot on its own turn an entire cross-service workflow into a single ACID transaction.

This lesson belongs to the **Transactions** chapter of the Data Persistence / Relational Access / ORM Hibernate module. The examples use **Java 17+**, **Jakarta Persistence (jakarta.persistence.*)**, **Hibernate ORM 6.x**, **Spring Boot 3.x/Spring Data JPA**, and **PostgreSQL**. The transaction boundary principles also apply when using Hibernate directly; specific configuration details may differ depending on the transaction manager, application, and database.

### Learning Objectives

After this lesson, you will be able to:

- Draw business transaction boundaries and decompose them into appropriate database transaction steps.
- Explain the relationship between **EntityManager/Session**, **persistence context**, **flush**, **commit**, and **rollback**.
- Understand what Spring's **@Transactional** defines and what it does **not** guarantee.
- Recognize the impact of **isolation**, **locks**, **@Version**, and DB constraints in concurrent transactions.
- Design an ordering workflow without calling a slow payment API inside a lock-holding transaction.
- Use **transactional outbox**, idempotency, and compensation when coordinating a database with external systems.
- Diagnose issues such as **save without commit**, **flush yet still rolled back**, **self-invocation**, **catching an exception preventing rollback**, and **bulk updates leaving managed entities stale**.

## 2. Distinguishing the Three Layers by Responsibility

| Criterion | Business Transaction | Hibernate/JPA Transaction | Database Transaction |
|---|---|---|---|
| Definition | Business goal and rules | Scope of work with entities and transaction API | SQL unit processed atomically by the DB |
| Who decides the boundary? | Domain/application workflow | Service, framework transaction manager, or JPA code | BEGIN/COMMIT/ROLLBACK on a DB connection, or a coordinating transaction manager |
| Can it span multiple requests? | Yes | Technically possible, though usually inadvisable | Generally avoid keeping open long; each DB transaction should be short |
| Includes external APIs? | Often yes | Does not automatically manage atomicity of HTTP/email | Cannot roll back ordinary HTTP/email calls |
| Failure recovery mechanism | Retry, state, compensation, saga | Mark rollback-only, rollback API, exception handling | Undo uncommitted changes within the transaction |
| Atomicity | Depends on the designed workflow | Relies on the coordinated transaction resource | ACID within the DB transaction scope |
| Example | Place order → payment → delivery | @Transactional placeDraftOrder() | INSERT order, UPDATE stock, INSERT outbox then COMMIT |

On a system using **one datasource and one local resource transaction**, a typical **@Transactional** method participates in **one physical DB transaction**. Here, a Hibernate transaction is not "an independent extra ACID layer"; it is the API/mechanism that coordinates work with the database transaction.

However, in applications with multiple resources, transaction propagation, JTA, or asynchronous callbacks, the "one @Transactional equals one DB transaction" relationship can change. Therefore, you must always ask **which transaction manager is used** and **which resources actually participate**.

## 3. Business Transaction: What Defines Success?

Suppose the **place order** use case has these steps:

1. The customer sends a request with a unique request ID.
2. Validate products and quantities.
3. Reserve stock quantities and save the order awaiting payment.
4. Request the payment gateway to process the amount.
5. Receive the result, transition the order to PAID or release the reserved stock.
6. Send an email and move the order into fulfillment.

To the customer, this is **one business transaction**: "Did my order go through or not?" Yet the steps do not all have to run inside a single database transaction.

### 3.1. Defining States Instead of Relying on One Very Long Function

A simple model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: Create order and reserve stock
    PENDING_PAYMENT --> PAID: Payment succeeded
    PENDING_PAYMENT --> CANCELLED: Payment failed or expired
    PAID --> FULFILLING: Start fulfillment
    FULFILLING --> COMPLETED: Delivery completed
    PAID --> REFUND_PENDING: Start refund
    REFUND_PENDING --> REFUNDED: Refund succeeded
~~~

Each state needs rules:

- Do not charge twice for the same request.
- Do not confirm twice and deduct stock twice.
- Do not transition CANCELLED directly to PAID if business rules forbid it.
- When payment fails, reserved stock must be released idempotently.
- An email delivery failure should not necessarily be allowed to "roll back" an already collected payment.

These rules cannot be expressed completely with **@Transactional** alone. The annotation only defines **a unit of work with a transactional resource**; it does not define a state workflow or handle external steps by itself.

### 3.2. One Business Operation May Require Multiple Commits

~~~text
T0  POST /orders          -> DB transaction A: reserve stock, create PENDING_PAYMENT, outbox
T1  Commit A              -> Order and reservation are durably persisted
T2  Worker calls payment API -> Transaction A is not held open
T3  Payment returns result
T4  DB transaction B      -> Update order to PAID or CANCELLED
T5  Commit B              -> Status takes effect
T6  Worker sends email    -> Can retry independently
~~~

**The business transaction succeeds** when the final states and related tasks satisfy the agreed conditions, not when transaction A commits. After A, the customer may only receive **an order awaiting payment**.

If holding inventory for several minutes is unsuitable, you can use a reservation with **expiresAt**, or defer stock reservation until just before payment. That is a business/inventory-capacity decision, not an automatic Hibernate feature.

## 4. Database Transaction: BEGIN, COMMIT, ROLLBACK, and ACID

At the PostgreSQL layer, a DB transaction can contain multiple SQL statements:

~~~sql
BEGIN;

UPDATE products
SET stock_quantity = stock_quantity - 2
WHERE id = 101 AND stock_quantity >= 2;

INSERT INTO purchase_orders (request_id, customer_id, status, total_amount)
VALUES ('req-abc', 45, 'PENDING_PAYMENT', 500000);

INSERT INTO outbox_events (id, aggregate_type, aggregate_id, event_type)
VALUES ('d50b68a2-9258-43e6-987e-5f6b0d4e9a20', 'PurchaseOrder',
        9001, 'OrderPlaced');

COMMIT;
~~~

This SQL only illustrates the sequence; in a real system you must **check the row count updated by the stock UPDATE**, retrieve the generated order ID, and build a properly formatted outbox payload. You must not deduct stock and commit when the conditional UPDATE modifies zero rows.

If an error occurs before COMMIT and the transaction rolls back:

~~~sql
ROLLBACK;
~~~

The DB discards uncommitted changes belonging to that transaction. The ACID properties are commonly summarized as follows:

| Property | Meaning in the Order Context |
|---|---|
| **Atomicity** | Either the entire set of DB operations in the transaction is committed, or they are rolled back; no half-saved state |
| **Consistency** | DB constraints/invariants are maintained across valid transitions; business correctness also depends on code and isolation |
| **Isolation** | Concurrent transactions see and affect data according to the chosen isolation level/locks |
| **Durability** | Once COMMIT is confirmed per DB configuration, changes are durably stored according to DB guarantees |

### 4.1. A "Database Transaction" Does Not Cover Every Side Effect

A PostgreSQL transaction **does not automatically roll back**:

- An HTTP POST already sent to a payment gateway.
- An email already sent.
- A file already uploaded to object storage.
- A message already published to an external broker not participating in the same distributed transaction.
- Work already executed on another thread/process.

Therefore, the following approach can leave inconsistent state:

~~~java
@Transactional
public void checkout() {
    saveOrder();
    paymentGateway.chargeCard();  // Side effect outside the DB.
    updateStock();
}
~~~

If the charge succeeds but `updateStock` fails and the DB transaction rolls back, **money may have been charged while the order no longer exists in the DB**. Rolling back the DB does not undo a payment API call as if it never happened.

### 4.2. Isolation Is Not Magic That Prevents All Race Conditions

Suppose stock is 1. Both transactions read 1 and decide to place an order for 1 item. If you only read and compute in Java without locks, versioning, or conditional SQL, two requests can accept the same item and cause overselling.

Constraints, row locks, optimistic locking, and atomic UPDATE statements work alongside isolation. Choosing a stronger isolation level can prevent certain anomalies, but typically requires **retrying on conflict** and evaluating performance.

## 5. How Hibernate Session and Persistence Context Participate in a Transaction

Hibernate manages entities inside a **persistence context**. A **managed** entity is tracked for changes; on flush, Hibernate generates the corresponding SQL and sends it to the DB over the connection participating in the transaction.

~~~mermaid
sequenceDiagram
    participant App as Application service
    participant EM as EntityManager / Hibernate Session
    participant PC as Persistence context
    participant DB as Database transaction
    App->>EM: begin / @Transactional
    App->>EM: find(Product, 101)
    EM->>DB: SELECT product
    DB-->>EM: row
    EM->>PC: Managed Product
    App->>PC: product.reserve(2)
    Note over PC: State changed in Java
    App->>EM: persist(PurchaseOrder)
    App->>EM: flush or commit
    EM->>PC: Dirty checking and action queue
    EM->>DB: UPDATE products, INSERT orders
    App->>EM: commit
    EM->>DB: COMMIT
    DB-->>App: Transaction completed
~~~

### 5.1. A Managed Entity Is Not a Committed Row

~~~java
Product product = entityManager.find(Product.class, 101L);
product.reserve(2);
// Java object already has the new stockQuantity.
// DB may not receive UPDATE until flush.
~~~

Inside the persistence context, **product.getStockQuantity()** reflects the Java change immediately. However, the DB is only synchronized when Hibernate flushes SQL. Whether another transaction sees that value depends on commit and isolation.

### 5.2. Persist, Save, Flush, and Commit Are Not Synonymous

| Operation | Primary Effect | Guarantees Commit? |
|---|---|---|
| **entityManager.persist(entity)** | Puts a new entity into the persistence context; Hibernate schedules INSERT or executes early if ID is needed | No |
| **repository.save(entity)** | Spring Data JPA decides between persist/merge depending on entity state | Does not guarantee commit on its own if inside an outer transaction |
| **entityManager.flush()** | Synchronizes pending SQL with the DB within the transaction | No |
| **repository.saveAndFlush(entity)** | Saves and requests a flush within the transaction | No |
| **transaction commit** | Completes the DB transaction after any necessary flush | Yes, if commit succeeds |
| **rollback** | Discards uncommitted changes in the DB transaction | Does not reverse changes in Java objects or external side effects |

Example:

~~~java
@Transactional
public Long createOrder(PurchaseOrder order) {
    entityManager.persist(order);
    entityManager.flush();
    return order.getId();
}
~~~

Only when the method returns does Spring's transaction interceptor perform the commit step. Thus, **a successful flush inside the method does not mean the commit is guaranteed to succeed**. Deferred constraints, connection errors, or other work in the transaction can still cause commit to fail.

With IDENTITY, Hibernate often needs to execute INSERT early to obtain the generated ID; with SEQUENCE, it can obtain the ID before INSERT. Do not infer that "having an ID" means "committed."

### 5.3. Auto Flush Before a Query

Hibernate may flush before a query when needed to ensure query results reflect pending changes, depending on flush mode, query space, and transaction. For example:

~~~java
product.changePrice(new BigDecimal("120.00"));
List<Product> expensive = entityManager.createQuery(
    "select p from Product p where p.price > :min",
    Product.class
).setParameter("min", new BigDecimal("100.00"))
 .getResultList();
~~~

An SQL UPDATE may appear **before the SELECT** even without an explicit flush call. This does not make the UPDATE committed. To understand the actual SQL order, inspect the logs for the current mapping/dialect/flush mode.

### 5.4. Persistence Context and DB Transaction Can Have Different Lifecycles

EntityManager/Session is not synonymous with a JDBC transaction. A Session can open before a transaction and close after it; with an **extended persistence context**, entities can remain managed across multiple transactions. This is why you should not keep a Session open for too long in stateless REST/service layers:

- Data in managed entities can become stale relative to other transactions.
- Entities, collections, and snapshots accumulate in memory.
- Change boundaries and rollback semantics become hard to reason about.

The standard pattern is **a short unit of work**, with transactions managed by the service and the context closed in the appropriate scope by the framework.

## 6. Direct Transactions with JPA and Hibernate

When not using Spring, an application using a **resource-local EntityManager** can control transactions with **EntityTransaction**:

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = em.find(Product.class, productId);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }
    product.reserve(quantity);

    PurchaseOrder order = new PurchaseOrder(customerId);
    em.persist(order);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

This snippet assumes `Product` has **reserve()** and `PurchaseOrder` has a matching constructor; the goal is to clarify the transaction API. **EntityTransaction** is for resource-local persistence units; in container-managed JTA environments, transactions are coordinated by the JTA manager and you do not call **em.getTransaction()** as shown above.

With the Hibernate native API:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Product product = session.get(Product.class, productId);
        product.reserve(quantity);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

This is the **Hibernate transaction API**. In a typical local JDBC setup, it starts/coordinates a **database transaction** rather than creating an independent "transaction copy" stored inside Hibernate.

In Spring applications, most services do not open a `Session` manually; the Spring transaction manager handles the `EntityManager`/connection and scopes the boundary via **@Transactional**.

## 7. @Transactional in Spring: A Logical Boundary Coordinated by the Framework

Example:

~~~java
@Service
public class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void changePrice(Long id, BigDecimal newPrice) {
        Product product = products.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));
        product.changePrice(newPrice);
        // Dirty checking generates UPDATE on flush/commit.
    }
}
~~~

When the method is invoked **through the Spring proxy** and the transaction manager is properly configured, the interceptor:

1. Determines the current transaction or opens a new one according to propagation.
2. Binds resources such as `EntityManager`/connection to the transaction scope.
3. Invokes the business method.
4. Commits on method success, or marks rollback-only/rolls back on exception according to rollback rules.
5. Cleans up resources/bindings according to the lifecycle.

The annotation does **not** mean:

- The framework will automatically retry every deadlock.
- Code outside the transaction (email, HTTP) will also be rolled back.
- Every method in the class gets an independent transaction.
- Every error rolls back under the same policy.
- Entity results automatically stay synced when another transaction commits.

### 7.1. Spring Transaction Boundary and Persistence Context

In a Spring Boot application using `JpaTransactionManager` with a single datasource, **@Transactional** typically binds an `EntityManager` to the thread executing the transaction. Repositories using the same transaction participate in that unit of work.

~~~text
HTTP Controller
      |
      v
Service @Transactional    <-- logical transaction boundary
      |
      +--> CustomerRepository.findById()
      +--> ProductRepository.lockById()
      +--> OrderRepository.save()
      +--> OutboxRepository.save()
      |
      v
Spring JpaTransactionManager
      |
Hibernate EntityManager / Session
      |
JDBC connection -> DB transaction -> COMMIT / ROLLBACK
~~~

If all repositories use **the same transaction manager, datasource, and resource**, the operations belong to one database transaction. If one repository uses a different datasource, do not assume they automatically participate in a single atomic commit. JTA/XA can coordinate multiple resources in some systems, but increases complexity and does not turn an ordinary HTTP API into an XA resource.

### 7.2. The Self-Invocation Pitfall

The code below easily misleads developers into thinking there are two transactions:

~~~java
@Service
public class OrderJob {
    public void run() {
        processBatch(); // Direct call to a method on the same object.
    }

    @Transactional
    public void processBatch() {
        // Database update logic.
    }
}
~~~

With standard **Spring proxy-based transactions**, calling **this.processBatch()** bypasses the proxy, so the annotation on `processBatch` may not be applied. Extract the transactional method into another bean and invoke it through that bean, or use `TransactionTemplate` where an explicit boundary is needed.

### 7.3. Do Not Pass a Session Across Threads

`EntityManager`/`Session` is **not thread-safe**. An **@Async** method running on another thread does not automatically inherit the parent thread's transaction-bound `EntityManager` under standard thread-local mechanics. If a worker needs to write to the DB, open a new transaction inside the worker and pass the required IDs/DTOs—do not pass a managed entity graph expecting it to remain attached to the same context.

## 8. A Cohesive Example: Creating an Order and Reserving Stock in One DB Transaction

The concrete model below intentionally limits the **Hibernate/DB transaction** to creating the order awaiting payment. No payment gateway is called inside this step.

### 8.1. PostgreSQL Schema

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    price NUMERIC(19,2) NOT NULL CHECK (price >= 0),
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_id VARCHAR(100) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_amount NUMERIC(19,2) NOT NULL CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19,2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT uq_order_item_product UNIQUE (order_id, product_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events(occurred_at, id) WHERE published_at IS NULL;
~~~

In production, use a migration tool such as Flyway/Liquibase to create the schema; Hibernate mappings do not replace controlled migrations. This example omits payment rules, expiry, and customer details to keep the focus on transaction boundaries.

### 8.2. Product and Optimistic Locking

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Version
    private long version;

    protected Product() {}

    public void reserve(int quantity) {
        if (quantity <= 0 || quantity > stockQuantity) {
            throw new IllegalStateException("Insufficient stock");
        }
        stockQuantity -= quantity;
    }

    public void release(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        stockQuantity += quantity;
    }

    public Long getId() { return id; }
    public BigDecimal getPrice() { return price; }
}
~~~

In this example, **reserve()** decrements `stockQuantity` as a simple form of reservation. A real system might separate **availableStock**, **reservedStock**, and **physicalStock** along with a reservation record having an expiry, so as not to conflate "reserving" with "selling."

### 8.3. Order as a Managed Aggregate

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public enum OrderStatus {
    PENDING_PAYMENT, PAID, CANCELLED
}

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "request_id", nullable = false, unique = true)
    private String requestId;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 32)
    private OrderStatus status = OrderStatus.PENDING_PAYMENT;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount = BigDecimal.ZERO;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL,
               orphanRemoval = true)
    private List<OrderItem> items = new ArrayList<>();

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(String requestId, Long customerId, Instant createdAt) {
        if (requestId == null || requestId.isBlank() || customerId == null) {
            throw new IllegalArgumentException("Invalid request");
        }
        this.requestId = requestId;
        this.customerId = customerId;
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    public void addItem(Product product, int quantity) {
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new IllegalStateException("Cannot modify processed order");
        }
        Objects.requireNonNull(product);
        if (quantity <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        BigDecimal price = product.getPrice();
        items.add(new OrderItem(this, product, quantity, price));
        totalAmount = totalAmount.add(
            price.multiply(BigDecimal.valueOf(quantity)));
    }

    public void markPaid() {
        if (status == OrderStatus.PAID) return;
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new IllegalStateException("Cannot pay cancelled order");
        }
        status = OrderStatus.PAID;
    }

    public void cancel() {
        if (status == OrderStatus.CANCELLED) return;
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new IllegalStateException("Refund must be processed separately");
        }
        status = OrderStatus.CANCELLED;
    }

    public Long getId() { return id; }
    public String getRequestId() { return requestId; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public List<OrderItem> getItems() {
        return java.util.Collections.unmodifiableList(items);
    }
}
~~~

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "order_items",
       uniqueConstraints = @UniqueConstraint(
           columnNames = {"order_id", "product_id"}))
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

    @Column(name = "unit_price", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderItem() {}

    OrderItem(PurchaseOrder order, Product product,
              int quantity, BigDecimal unitPrice) {
        this.order = Objects.requireNonNull(order);
        this.product = Objects.requireNonNull(product);
        this.quantity = quantity;
        this.unitPrice = Objects.requireNonNull(unitPrice);
    }

    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}
~~~

In a real Java project, place each top-level public type in its own file. The code snippets group multiple classes for explanation, rather than forming a single ready-to-compile Java file. **OrderItem** is an associative entity holding a snapshotted price; **Product** is independent and therefore must not cascade removal to `Product`.

### 8.4. Outbox Event Written in the Same Transaction

~~~java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "outbox_events")
public class OutboxEvent {
    @Id
    private UUID id;

    @Column(name = "aggregate_type", nullable = false, length = 80)
    private String aggregateType;

    @Column(name = "aggregate_id", nullable = false)
    private Long aggregateId;

    @Column(name = "event_type", nullable = false, length = 100)
    private String eventType;

    @Column(name = "occurred_at", nullable = false)
    private Instant occurredAt;

    @Column(name = "published_at")
    private Instant publishedAt;

    protected OutboxEvent() {}

    public OutboxEvent(String aggregateType, Long aggregateId,
                       String eventType, Instant occurredAt) {
        this.id = UUID.randomUUID();
        this.aggregateType = aggregateType;
        this.aggregateId = aggregateId;
        this.eventType = eventType;
        this.occurredAt = occurredAt;
    }
}
~~~

This minimal example stores the event type and `aggregateId`; in practice you may need **JSONB payload, schema version, correlationId, tenantId**, and metadata so consumers can process events without re-querying mutated tables.

### 8.5. Repositories and Transaction Service

~~~java
public interface ProductRepository extends JpaRepository<Product, Long> {
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select p from Product p where p.id = :id")
    Optional<Product> lockById(@Param("id") Long id);
}

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
    Optional<PurchaseOrder> findByRequestId(String requestId);
}

public interface OutboxRepository extends JpaRepository<OutboxEvent, UUID> {}
~~~

These are three separate interfaces in the repository package, requiring imports for the entity types, **JpaRepository**, **Optional**, **UUID**, **@Lock**, **LockModeType**, **@Query**, and **@Param**. The `PESSIMISTIC_WRITE` lock is used during `reserve` to prevent two transactions from concurrently deducting from the same stale stock quantity.

~~~java
public record OrderLineRequest(Long productId, int quantity) {}
public record PlaceOrderRequest(
    String requestId, Long customerId, List<OrderLineRequest> lines
) {}
~~~

~~~java
@Service
public class PlaceOrderService {
    private final ProductRepository products;
    private final PurchaseOrderRepository orders;
    private final OutboxRepository outbox;

    public PlaceOrderService(ProductRepository products,
                             PurchaseOrderRepository orders,
                             OutboxRepository outbox) {
        this.products = products;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public Long placeOrder(PlaceOrderRequest request) {
        if (request == null || request.requestId() == null
                || request.requestId().isBlank()
                || request.customerId() == null
                || request.lines() == null || request.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order request");
        }

        var existing = orders.findByRequestId(request.requestId());
        if (existing.isPresent()) {
            return existing.get().getId();
        }

        var sorted = request.lines().stream()
            .sorted(java.util.Comparator.comparing(OrderLineRequest::productId))
            .toList();

        java.util.Set<Long> seen = new java.util.HashSet<>();
        PurchaseOrder order = new PurchaseOrder(
            request.requestId(), request.customerId(), Instant.now());

        for (OrderLineRequest line : sorted) {
            if (line == null || line.productId() == null
                    || line.quantity() <= 0
                    || !seen.add(line.productId())) {
                throw new IllegalArgumentException("Duplicate or invalid order line");
            }

            Product product = products.lockById(line.productId())
                .orElseThrow(() ->
                    new IllegalArgumentException("Product does not exist"));
            product.reserve(line.quantity());
            order.addItem(product, line.quantity());
        }

        PurchaseOrder saved = orders.save(order);
        outbox.save(new OutboxEvent(
            "PurchaseOrder", saved.getId(), "OrderPlaced", Instant.now()));
        return saved.getId();
    }
}
~~~

Java and Spring imports are omitted in the service to emphasize the transaction boundary; when placing this into a project, add **@Service**, **@Transactional**, entities/repositories, **Instant**, **List**, and the corresponding record types. Order lines are processed in **ascending productId order** so concurrent transactions locking multiple `Product` rows acquire locks in a consistent order, reducing deadlock risk from inverted lock order.

**Practical note on the example:** before calling **sorted()**, the request should validate that every element is non-null and `productId` is non-null; here, input validation should be treated as a separate API/service validation step so the comparator never receives null. In production code, move list validation before the sort step, then lock and process the data.

The transaction performs:

1. Check `requestId` to detect duplicate requests.
2. Lock each `Product`, validate, and deduct stock.
3. Create `PurchaseOrder` and `OrderItem` with snapshotted prices.
4. Save `OutboxEvent`.
5. Commit **stock, order, items, and outbox together**, or roll back all of them if any step fails.

There is **no** HTTP call to the payment gateway inside this method. After commit, an independent worker processes the outbox.

### 8.6. Idempotency and Duplicate-Request Races

**Calling findByRequestId() before insert is not enough against concurrency.** Two requests with the same `requestId` can both find no existing order and both attempt INSERT. **UNIQUE(request_id)** in the DB is the final line of defense.

When a transaction hits a unique constraint violation, do not catch the exception and continue querying through a transaction already marked rollback-only. Let the transaction fail, then in **a new transaction** re-read the order by `requestId` and return the existing result if the request content is compatible with the original request. A duplicate `requestId` with a different payload must be rejected according to the contract.

The goal of idempotency is that **multiple calls for the same request create only one logical order**, not "never encountering an exception" under contention.

## 9. From Database Commit to Payment: Outbox and Multi-Step Business Transactions

### 9.1. Why Not Publish Directly Right After Saving?

A seemingly simple approach:

~~~java
@Transactional
public void placeOrder(...) {
    saveOrder();
    eventBroker.publish("OrderPlaced");
}
~~~

Two failure modes can occur:

- The broker receives the event and then the DB transaction rolls back: consumers process an order that **does not exist**.
- The DB commits successfully but the process crashes before sending the event: the order exists yet **no event is ever published**.

**Transactional outbox** solves the consistency between **business data and the intent to emit an event** by writing the event as a row in **the same DB transaction**.

~~~mermaid
sequenceDiagram
    participant API as PlaceOrderService
    participant DB as PostgreSQL
    participant PUB as Outbox publisher
    participant BR as Message broker
    participant PAY as Payment worker
    API->>DB: BEGIN; update stock; insert order; insert outbox
    API->>DB: COMMIT
    DB-->>API: Order and outbox committed together
    PUB->>DB: Read unpublished outbox rows
    PUB->>BR: Publish OrderPlaced with event ID
    BR->>PAY: Deliver event
    PAY->>PAY: Call payment provider with idempotency key
    PAY->>DB: New transaction: update status and outbox
~~~

The publisher can crash after sending the event but before marking **published_at**. Upon restart, it may publish **the same event again**. Therefore, outbox usually provides **at-least-once delivery**; **consumers must be idempotent** by `eventId` or business key—never assume end-to-end exactly-once delivery.

In a multi-publisher environment, a safe row-claiming mechanism is needed, such as **SELECT ... FOR UPDATE SKIP LOCKED**, a leased/processing status, or a CDC solution; avoid letting two workers process the same row without coordination. A full design must also handle retries, dead-letter queues, and lease durations.

### 9.2. Payment Events and Confirmation Transaction

When the gateway returns a result, the service receives a callback:

~~~java
@Transactional
public void markPaid(Long orderId, String gatewayEventId) {
    // 1. Check in the DB whether gatewayEventId has already been processed.
    // 2. Load and lock PurchaseOrder; verify current status.
    // 3. Transition PENDING_PAYMENT -> PAID at most once.
    // 4. Write PaymentProcessed / OrderPaid to outbox.
    // 5. Commit in the same transaction.
}
~~~

This is an algorithmic skeleton, not a complete implementation. To avoid processing duplicate callbacks, you need an inbox table or unique constraint on **gatewayEventId** and state-transition checks. Do not assume a callback enters the method only once.

When payment fails:

~~~text
Transaction B:
  - Receive and deduplicate PaymentFailed
  - Lock PENDING_PAYMENT order
  - Transition status to CANCELLED
  - Release reserved stock (at most once per order)
  - Write OrderCancelled to outbox
  - Commit
~~~

If the gateway collected payment and then delivered the result late after the order was cancelled, do not silently flip the order to PAID bypassing business rules. You need a reconciliation, refund/compensation, and anomaly state-management workflow.

### 9.3. What Is a Saga in This Context?

A **Saga** coordinates a business transaction across multiple local transactions, usually with **compensating actions** when a later step fails:

| Committed Step | Later Step Fails | Compensating Action |
|---|---|---|
| Reserve stock and create PENDING_PAYMENT order | Payment declined | Cancel order, release stock |
| Payment collected successfully | Unable to ship | Initiate refund workflow, notify customer |
| Shipment created | Customer cancels per policy | Cancel waybill or process return |

**Compensation is not a physical rollback** of an already committed DB transaction. It is a new business action that can itself fail and requires retries and auditing. State transitions must use idempotency, versioning/locks, timeouts, and reconciliation to ensure the workflow eventually converges to a valid state.

## 10. Isolation: What Do Concurrent Transactions See?

Isolation level belongs to the DB transaction, not an independent Hibernate annotation that "holds a private copy of data." PostgreSQL supports levels with specific semantics; in practice **READ COMMITTED** is PostgreSQL's default, while **REPEATABLE READ** and **SERIALIZABLE** provide stronger properties and may force transaction retries.

| Isolation Level | General Goal / Semantics | Key Notes |
|---|---|---|
| READ UNCOMMITTED | SQL standard permits certain uncommitted reads | PostgreSQL treats it identically to READ COMMITTED |
| READ COMMITTED | Each statement generally sees data committed before the statement began | Two SELECTs in the same transaction can see different results |
| REPEATABLE READ | Maintains a more consistent snapshot for a transaction | PostgreSQL snapshot isolation still requires understanding write conflicts; does not prevent all cross-row invariants |
| SERIALIZABLE | Aims to ensure outcomes equivalent to a serial execution order | Can reject/abort a transaction due to serialization failure; requires full retry |

### 10.1. First-Level Cache and Database Isolation Are Two Different Layers

Suppose Session A has loaded Product #101 with `stock=10`. Session B deducts stock and commits `stock=8`.

In Session A, calling **entityManager.find(Product.class, 101L)** again may return **the same managed object with stock=10** without querying the DB. That result comes from the **persistence context**, even though a database under READ COMMITTED would show `stock=8` to a fresh SELECT.

If A calls **refresh()**, Hibernate requests a re-read from the DB, though the observed value still depends on the current snapshot/isolation. Therefore, never infer that "under READ COMMITTED, managed entities always auto-refresh."

### 10.2. Lost Update and Optimistic Locking

Add:

~~~java
@Version
private long version;
~~~

to `Product`/`Order` so Hibernate checks the version when updating a managed entity. The SQL may take the form:

~~~sql
UPDATE products
SET stock_quantity = ?, version = ?
WHERE id = ? AND version = ?;
~~~

When another transaction has already incremented the version, the UPDATE matches no rows and Hibernate reports an optimistic locking failure. The application must roll back and **retry the entire use case in a new transaction**, or return a conflict notice to the user.

**@Version does not auto-refresh read data**, and does not apply identically to bulk JPQL/native SQL. If a service uses bulk UPDATE, review versioning/locking so concurrency rules are not bypassed.

### 10.3. Pessimistic Locking

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select p from Product p where p.id = :id")
Optional<Product> lockById(@Param("id") Long id);
~~~

On supporting DBs, Hibernate uses the corresponding locking mechanism (for example `SELECT ... FOR UPDATE` in applicable PostgreSQL cases). Another transaction attempting to lock or update the same row may have to wait or fail with a timeout/deadlock depending on configuration.

Locking protects short reservation transactions, but **you must not hold locks while calling a payment gateway over the network**. External I/O wait times keep locks and connections occupied, reducing throughput.

### 10.4. Atomic Conditional UPDATE

Another option for inventory:

~~~sql
UPDATE products
SET stock_quantity = stock_quantity - :qty,
    version = version + 1
WHERE id = :id
  AND stock_quantity >= :qty;
~~~

If the affected row count is 1, the reservation succeeded; if 0, the product does not exist or stock is insufficient (distinguish with an additional query if needed). This is an example of an **atomic operation in the DB**, rather than "reading in Java and hoping there is no race." When using JPQL bulk/native SQL, remember that already-managed `Product` entities may become stale and that mismatch must be handled; if updating `version` via SQL, maintain the contract with managed entity updates.

## 11. Propagation: One Business Operation Can Create Multiple Physical Transactions

Spring provides **@Transactional(propagation = ...)**. Propagation defines whether a method invoked inside or outside an existing transaction joins it or opens another transaction.

| Propagation | Common Meaning | Remember |
|---|---|---|
| REQUIRED (default) | Join existing transaction; open a new one if none exists | Service methods calling each other can share **the same physical transaction** |
| REQUIRES_NEW | Suspend existing transaction, open an independent transaction | Commits/rolls back independently; may require an extra connection/resource |
| NESTED | Create a nested scope using a savepoint when supported by the transaction manager | Does not mean opening an independent DB transaction; JPA support depends on the transaction manager |
| SUPPORTS | Join if a transaction exists, run non-transactionally if not | Does not guarantee atomic writes without an outer transaction |
| MANDATORY | Require an existing transaction | Throws an error if caller has no transaction |
| NOT_SUPPORTED | Run without a transaction, suspending any existing one | Useful for tasks that shouldn't hold a transaction, but requires understanding context/resources |
| NEVER | Must not be called when a transaction exists | Throws an error if caller has an active transaction |

### 11.1. REQUIRED: Multiple Logical Scopes, One Physical Transaction

~~~java
@Transactional
public void placeOrder() {
    reserveStockService.reserve(); // Also @Transactional REQUIRED.
    orderRepository.save(order);
}
~~~

If `reserve()` is called through the Spring proxy and uses the same transaction manager, it usually **joins the open transaction**. No separate commit occurs when `reserve()` returns: commit happens when the outer transaction completes.

A common trap:

~~~java
@Transactional
public void outer() {
    try {
        innerService.requiredOperation();
    } catch (RuntimeException ex) {
        // Catch error and assume we can continue and commit.
    }
    saveSomethingElse();
}
~~~

If the inner `REQUIRED` interceptor marks the physical transaction as **rollback-only**, the outer method may keep running only to receive **UnexpectedRollbackException** at commit instead of committing. Catching the exception does not clear the rollback-only flag. Define recovery logic and transaction boundaries explicitly instead of using an empty catch to "force commit."

### 11.2. REQUIRES_NEW: Independent Transaction, Not a Cure-All for Errors

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordAudit(String action) {
    auditRepository.save(new AuditEntry(action));
}
~~~

If called through another bean's proxy while an outer transaction is active, the audit record can commit independently even if the outer transaction rolls back.

However, this creates an **intentional** inconsistency: an audit record stating "order placement attempted" persists even though placing the order failed. That may be right for an attempt audit, yet **inappropriate** if the audit is interpreted as "order successfully created."

`REQUIRES_NEW` carries extra cost: another transaction that may need a new connection while the outer transaction is still holding a connection and locks. If the pool is small, many threads concurrently calling `REQUIRES_NEW` can exhaust connections and risk resource deadlock. Do not overuse it to "persist logs even when the transaction fails" without clear semantics.

### 11.3. NESTED and Savepoints

With a JDBC transaction manager that supports savepoints, **NESTED** can roll back part of the work to a savepoint without rolling back the entire outer transaction. However, with **JpaTransactionManager**, savepoints and the persistence context do not automatically share identical semantics for all managed entities; check the capabilities of your transaction manager and database. **Do not use NESTED as a default drop-in replacement for REQUIRES_NEW** without verifying it against your actual configuration.

## 12. Rollback Rules: Which Exceptions Trigger Rollback?

In typical Spring proxy-based configurations:

- **RuntimeException** and **Error** roll back the transaction by default.
- **Checked exceptions** do not roll back by default unless configured via rollback rules such as **rollbackFor**.
- If a method catches an exception and returns normally, the interceptor may **commit**, unless the transaction was already marked rollback-only.
- Some transactions may be marked rollback-only after a persistence/DB error even if code caught the exception.

Example requiring rollback for a checked exception:

~~~java
@Transactional(rollbackFor = BusinessRuleException.class)
public void approveOrder(Long orderId) throws BusinessRuleException {
    // Entity operations...
    if (someRuleIsBroken()) {
        throw new BusinessRuleException("Cannot approve");
    }
}
~~~

This example assumes **BusinessRuleException extends Exception**, and **someRuleIsBroken()** is a business condition. In production code, choose consistent exceptions and rollback semantics right at service design time.

### 12.1. Catching an Exception Just to Log Does Not Handle Rollback

~~~java
@Transactional
public void dangerousExample() {
    repository.save(newOrder);
    try {
        validateWithRemoteService();
    } catch (Exception ex) {
        log.warn("Remote service failed", ex);
    }
    // Method returns normally => may commit.
}
~~~

In this example, if business rules require remote validation to succeed before creating the order, this code is wrong because the exception is swallowed. Conversely, if remote validation is optional, the transaction may commit—this must be an explicit business decision.

Especially with **PersistenceException**, flush/constraint/connection errors can leave the transaction invalid. You should normally roll back and start a new transaction rather than catching and continuing to operate on a broken `EntityManager`.

### 12.2. DB Rollback Does Not Roll Back Java Objects

If `Product` in Java had `stockQuantity` reduced from 10 to 8, and the DB transaction rolls back, that Java object **does not automatically revert to stockQuantity=10 via reverse assignment by Hibernate**. After rollback, the persistence context/managed state can no longer be trusted to continue. End the unit of work, discard old objects, and reload in a new transaction when needed.

Likewise, Java variables, written logs, metric counters, internal events, and HTTP requests do not automatically revert to their state before rollback.

## 13. Transaction Timeout and Business Boundary Length

Long DB transactions carry costs:

- Hold locks longer, causing contention in other transactions.
- Hold MVCC snapshots longer, affecting vacuum/cleanup in PostgreSQL.
- Hold connections or transactional resources for a long time depending on configuration.
- Grow transaction logs/undo or WAL during large write tasks.
- Increase rollback work when late errors occur.

Therefore, the following method poses risks:

~~~java
@Transactional
public void processAllOrders() {
    for (PurchaseOrder order : repository.findAll()) {
        callShippingApi(order);  // Remote I/O, does not participate in DB transaction.
        updateOrder(order);
    }
}
~~~

Replace it with:

1. Split work into bounded batches.
2. Give each batch a short DB transaction.
3. Write events/outbox for external work.
4. Let workers handle external APIs outside long DB transactions.
5. Save checkpoints and use idempotency for retries.

~~~java
@Transactional(timeout = 10)
public void processOneBatch(List<Long> orderIds) {
    // Only read/modify DB data in a small batch.
}
~~~

**timeout** is configured per transaction manager/DB/driver and does not guarantee that every blocking Java call will be interrupted right when the deadline expires. Do not use timeout as a substitute for designing short boundaries.

## 14. Read-Only Transactions and Consistency

~~~java
@Transactional(readOnly = true)
public OrderView findOrder(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();
    return toView(order);
}
~~~

**readOnly = true** is typically a hint helping Spring/Hibernate adjust flush/transaction behavior, potentially reducing overhead for reads. It is **not a security restriction or an absolute guarantee against writes** across all databases, nor does it replace user permissions/DB grants.

A read use case may require consistency across multiple queries. For example:

~~~text
SELECT order
SELECT items
SELECT payments
~~~

Under READ COMMITTED, separate queries can observe other commits in between. If the application needs a consistent snapshot for a report, consider REPEATABLE READ, a read model, or a combined query; however, long transactions holding snapshots also have costs. **Do not raise isolation merely hoping data becomes "more accurate" without defining the anomaly to prevent.**

## 15. Bulk JPQL, Native SQL, and Persistence Context Synchronization

A bulk JPQL update:

~~~java
int updated = em.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("id", orderId)
    .executeUpdate();
~~~

can update the database directly **without synchronizing already-managed entity state** in the persistence context and without going through normal per-entity dirty checking/@Version lifecycles. If an `Order` was loaded prior to the bulk update, **order.getStatus()** may still hold the old value.

Strategies:

- For a single entity, usually prefer **load managed + business method**.
- For large bulk jobs, run DML in a separate transaction/context and manage versioning if needed.
- **flush** pending changes before bulk DML when necessary, then **clear** or **refresh** relevant entities.
- Do not call `clear` while unflushed changes that the application needs to keep are still pending.

Spring Data JPA provides:

~~~java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
int updateStatus(@Param("id") Long id,
                 @Param("status") OrderStatus status);
~~~

These flags affect the entire persistence context in the transaction, not just the query's entity. Know which other entities might currently be managed before using them.

## 16. Open Session in View and Where Transactions Actually End

A web application may enable **Open Session/EntityManager in View (OSIV)**, keeping the persistence context open through the controller/serialization phase, even after the service transaction has ended.

That does **not** mean a single DB transaction stays open until the end of the HTTP response. Persistence context and DB transaction have different lifecycles.

Risks:

- JSON serializers accessing LAZY associations outside the service and triggering unexpected queries.
- N+1 queries over entity lists.
- Previously loaded data remaining managed in the context without auto-refreshing.
- Hard-to-explain DB access boundaries for a request.

A common policy:

~~~yaml
spring:
  jpa:
    open-in-view: false
~~~

Then the service builds a DTO inside the transaction:

~~~java
@Transactional(readOnly = true)
public OrderDetailView getOrder(Long id) {
    PurchaseOrder order = repository.findDetailById(id)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));
    return mapToView(order);
}
~~~

The example assumes the DTO/methods already exist in the project. Disabling OSIV requires proper fetch plans/DTOs; do not fix **LazyInitializationException** by turning every association EAGER.

## 17. Transaction Units and Entity Count Limits

A job processing 200,000 orders should not use one persistence context/transaction just because it appears as "one business task" on an admin screen.

~~~text
Business task: reconcile all of October
  ├─ DB txn #1: reconcile orders 1..200
  ├─ DB txn #2: reconcile orders 201..400
  ├─ ...
  └─ DB txn #1000: reconcile final batch
~~~

Each batch should have:

- A stable selection criterion (e.g., keyset by ID or checkpoint).
- Its own transaction; entity context ends after the batch.
- Durably recorded results so retries do not misprocess data.
- Bounded size of the loaded object graph.
- Per-batch error handling—never swallow an error and continue in a rollback-only transaction.

Within a transaction processing many entities, periodic **flush + clear** can reduce the number of managed objects, yet **does not shorten the DB transaction**. When everything truly must happen atomically and data volume is huge, revisit the business/locking design or use a specialized approach rather than simply leaving a transaction open for hours.

## 18. Observing Transaction Boundaries with Logs and SQL

### 18.1. Logging Configuration While Learning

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
    org.springframework.transaction: TRACE
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

In learning environments, transaction logs show when Spring starts/joins/completes a transaction; SQL logs show DML executed on flush. **TRACE bind parameters may contain sensitive data**—only enable them in appropriate environments and never by default in production.

SQL logs do **not** always print SQL BEGIN/COMMIT in the same format; JDBC drivers, connection pools, and transaction managers have separate log sources. Therefore, to prove a commit occurred, rely on transaction lifecycle, data observed from another transaction, and DB instrumentation rather than inferring it merely from the appearance of an UPDATE.

### 18.2. Hibernate Statistics

~~~java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sf = emf.unwrap(SessionFactory.class);
Statistics stats = sf.getStatistics();

long flushCount = stats.getFlushCount();
long entityInsertCount = stats.getEntityInsertCount();
long entityUpdateCount = stats.getEntityUpdateCount();
long preparedCount = stats.getPrepareStatementCount();
~~~

The example assumes `emf` is an injected `EntityManagerFactory`. These counters are cumulative across the entire `SessionFactory`; they do not represent a single request when multiple transactions run concurrently. In particular, **flushCount does not equal commitCount** and **preparedCount does not equate to committed DB rows**.

### 18.3. Measuring What Truly Matters

For an order creation service:

- Transaction duration and lock wait time.
- Number of SELECT/UPDATE/INSERT statements and affected rows.
- Rates of optimistic locking failures, deadlocks, and lock timeouts.
- Retry rate by `requestId` and duplicate outbox event publications.
- Time from PENDING_PAYMENT to PAID/CANCELLED.
- Number of expired inventory reservations and cases needing payment reconciliation.

Measure **business outcomes** alongside DB metrics. A system with fast SQL that collects payment while losing the order is a broken system.

## 19. Testing Critical Transaction Scenarios

Integration tests should use the same database engine as deployment, such as PostgreSQL via Testcontainers, when testing row locks, isolation, unique constraints, and deadlocks. H2 is convenient for small tests but does not guarantee PostgreSQL concurrency behavior.

### 19.1. Recommended Tests

| Scenario | Expected Outcome |
|---|---|
| Create order and outbox in one transaction | Order, items, stock, and outbox are all committed together |
| Insufficient stock after deducting another product | Full rollback: no stock lost, no order/outbox created |
| Flush then throw RuntimeException | DB rolls back despite previously sent SQL |
| `@Transactional` method throws checked exception | Verify rollback rules; add `rollbackFor` if business requires it |
| Two requests with duplicate `requestId` | One logical order via unique constraint/idempotency |
| Two requests concurrently reserve the last item | No overselling; lock or version reports conflict appropriately |
| Payment succeeds but email fails | Order remains PAID; email can retry per workflow |
| Outbox publishes then process crashes | Event may be re-published; consumer handles it idempotently |
| Bulk update in context with loaded entity | Managed entity may become stale; clear/refresh needed |
| `REQUIRES_NEW` audit commits, outer rolls back | Audit can still exist; valid if recording an "attempt" |
| Self-invocation `@Transactional` | Observe actual transaction and fix via bean/proxy boundary |
| Two concurrent transactions update `@Version` entity | One update fails with conflict if using an old version |

### 19.2. Test Skeleton: Rollback After Flush

~~~java
@Service
public class FailingOrderService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void createThenFail(PurchaseOrder order) {
        em.persist(order);
        em.flush();
        throw new IllegalStateException("Test rollback");
    }
}
~~~

An integration test calls this method **through the Spring bean proxy**, catches the exception, and then queries in **a new transaction/persistence context** to verify the order does not exist. Do not use a test method wrapped in an auto-rolling-back test transaction and assume you have proven the service commits/rolls back independently, because the test transaction can wrap or mask the result.

### 19.3. Test Skeleton: Two Separate Transactions

~~~java
// Transaction 1:
Product firstRead = emA.find(Product.class, productId);

// Independent Transaction 2:
Product modified = emB.find(Product.class, productId);
modified.changePrice(new BigDecimal("200.00"));
// emB commit

// Back to context A:
Product sameManaged = emA.find(Product.class, productId);
// May still be firstRead with the old price.
~~~

To run this code, properly initialize two `EntityManager` instances and transactions, implement `Product.changePrice()`, commit B, and manage A under the appropriate isolation. The goal is to illustrate that **database commit** and **persistence context refresh** are two distinct events.

### 19.4. Testing Concurrency Beyond Just Two Fast Threads

For overselling or unique `requestId`, tests should use a synchronization barrier so two transactions **actually collide in the conflict window**, rather than firing two random HTTP requests and concluding "it never failed." Verify the final state in the DB: `stock >= 0`, one order per `requestId`, single state transition, and the exact logical count of outbox events.

## 20. Common Pitfalls

| Symptom | Common Root Cause | Fix |
|---|---|---|
| `save` ran but DB does not show data yet | Transaction not yet committed, flush vs commit, or isolation | Check transaction boundary and commit status |
| Flushed yet no record after error | Transaction rolled back after flush | This is proper ACID; do not treat flush as commit |
| HTTP charge succeeded but order rolled back | External side effect inside local transaction | Outbox/saga, idempotency, and compensation |
| `@Transactional` has no effect | Self-invocation, call bypassing proxy, wrong transaction manager | Extract bean and call via proxy; verify config |
| Caught exception yet data still committed | Interceptor sees method return normally | Define rollback rule, rethrow, or mark rollback explicitly |
| Caught DB error and kept operating, commit failed | Transaction already rollback-only or connection broken | Roll back, open a new transaction |
| Outer caught inner `REQUIRED` exception but got `UnexpectedRollbackException` | Inner marked transaction rollback-only | Redesign propagation/error handling |
| `REQUIRES_NEW` exhausted connection pool | Outer and inner hold resources/connections simultaneously | Review propagation and pool size |
| Two requests deducted stock resulting in negative stock | Race condition, missing lock/atomic UPDATE | Pessimistic lock, `@Version`, conditional UPDATE, and DB CHECK |
| Order created twice on HTTP retry | Missing idempotency key/unique constraint | `UNIQUE request_id` and retry lookup in a new transaction |
| Entity shows old price after DB commit | Persistence context first-level cache | New context/transaction or refresh |
| Bulk UPDATE succeeded but object still holds old value | Bulk DML bypasses entity state | Appropriate flush/clear or refresh |
| Read-only query holds locks or long snapshots | Long transaction / high isolation | Shorten scope, pick isolation per target anomaly |
| Large job runs out of RAM and commits very slowly | One persistence context/transaction holding too many entities | Batch transactions + pagination/keyset |
| Duplicate messages in event broker | Outbox at-least-once and publisher retries | Deduplicate by `eventId`, idempotent consumer |
| Email sent in `AFTER_COMMIT` lost on crash | In-process callback is not durable | Outbox + retrying worker |
| `@Version` does not stop bulk UPDATE overwrite | Query bypasses standard dirty checking/versioning | Add version predicate or redesign |

## 21. Comprehensive Practice Exercises

### Exercise 1 — Decompose a Transaction

Draw a diagram of the "place order → payment → delivery" business transaction. Split it into at least three database transactions:

1. Create `PENDING_PAYMENT`, reserve stock, write outbox.
2. Process payment callback, update status, write outbox.
3. Record shipment/fulfillment upon receiving the appropriate event.

Identify **which steps can be physically rolled back** and **which steps require compensation**.

### Exercise 2 — Prove Flush Differs from Commit

Write a `@Transactional` method that persists an `Order` and calls `flush()`. After `flush()`, throw a `RuntimeException`. In a test using a new transaction, verify the DB contains no `Order` and stock is unchanged. Observe that SQL logs may still show INSERT/UPDATE before rollback.

### Exercise 3 — Reproduce an Inventory Race Condition

Create a `Product` with 1 item left and have two independent transactions try to order it simultaneously. First test read-then-update without locking and observe the risk; then fix it using **PESSIMISTIC_WRITE** or **atomic conditional UPDATE**. Verify stock never goes negative and only one request succeeds in reserving.

### Exercise 4 — Idempotency on HTTP Retries

Send the same `requestId` twice (sequentially and concurrently). Verify the DB unique constraint, how the application reads back the existing result in a new transaction after conflict, and whether a changed payload under the same `requestId` is rejected.

### Exercise 5 — Exceptions and Propagation

Create an outer `REQUIRED` calling an inner `REQUIRED` that throws a `RuntimeException`; try catching the exception in outer and observe **rollback-only/UnexpectedRollbackException**. Then switch inner to `REQUIRES_NEW` in a meaningful audit use case and observe commit independence. Do not apply a new propagation mode merely to silence exceptions.

### Exercise 6 — Outbox and Crash Recovery

Simulate a publisher sending an event and crashing before marking it published. After restart, it sends the event again. Write a consumer that deduplicates by `eventId` so payment is not charged or the order confirmed twice.

### Exercise 7 — Stale Data and Bulk DML

Open a persistence context, load `Order`, execute a bulk JPQL UPDATE, observe the stale object, then clear/refresh. Repeat the experiment with two transactions and appropriate isolation; distinguish staleness caused by first-level cache from DB snapshots.

### Exercise 8 — Redesign a Large Job

A job needs to update 100,000 orders and call an external service. Design a per-batch transaction plan with checkpoints, outbox, retries, and timeouts. Explain why a single `@Transactional` wrapping the entire job should not be used and why `flush+clear` alone does not solve lock/transaction age issues.

## 22. Production Readiness Checklist for a Hibernate Use Case

- **Business outcome:** what state defines system success or failure?
- **DB atomicity:** which UPDATE/INSERT/DELETE operations must commit or roll back together?
- **Transaction manager:** do the repositories actually share the same datasource and transaction manager?
- **Scope:** is the transaction short enough, avoiding external I/O and long waits?
- **Validation/constraints:** are appropriate FK, UNIQUE, NOT NULL, CHECK constraints, and business validations in place?
- **Concurrency:** are versions, row locks, or atomic SQL used for critical contention points?
- **Exception policy:** which errors roll back, which require retries, and are any catch blocks swallowing exceptions?
- **Idempotency:** can duplicate requests, callbacks, or events cause double charging or overselling?
- **External systems:** are outbox/compensation in place when needed instead of assuming DB rollback reverts HTTP calls?
- **Persistence context:** is anyone holding a Session too long, merging detached graphs indiscriminately, or expecting entities to auto-refresh?
- **Monitoring:** are transaction duration, lock waits, deadlocks/serialization failures, outbox lag, and business state metrics tracked?
- **Integration tests:** have rollback, commit, concurrency, and crash cases been executed against a representative database/dialect?

## 23. Conclusion

A mental model you can carry to every Hibernate application:

**Business transaction** is about **what the user needs completed**. It can span multiple steps, services, and commits, managed through states, idempotency, retries, and compensation.

**Hibernate/JPA transaction** is about **how the application manages entities and SQL inside a unit of work**. `Session`/`EntityManager` holds the persistence context, Hibernate performs dirty checking and flushing, and the transaction API/framework coordinates commit or rollback.

**Database transaction** is about **the true ACID boundary of data operations**. It provides commit/rollback/isolation/locking for statements within the transaction, yet does not automatically undo external side effects like charging money, sending email, or publishing messages.

For small operations, a single **@Transactional** service method can cover both the business goal and the database transaction. For larger operations, **split them into short, reliable DB transactions**, persist durable state between steps, coordinate via outbox, and compensate when needed.

**The most important question is not "Did I add @Transactional?" but "Which changes must be atomic together, how are external systems coordinated, and if a step fails, what is the next valid business state?"** When you answer that clearly, you will place Hibernate transactions properly, protect data under contention, and avoid confusing flushing a Java object with completing the entire business process.
