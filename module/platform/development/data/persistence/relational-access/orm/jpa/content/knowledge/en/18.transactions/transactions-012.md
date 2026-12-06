# Designing One Transaction for All Related Business Changes

A business request rarely modifies just a single row in the database. When a customer places an order, the system may have to create the order, create line items, reserve inventory, record processing status, and save an event so other systems know the order was created. If only part succeeds, data becomes inconsistent: the order exists while inventory was never reserved, or inventory decremented without a corresponding order.

In JPA, **a transaction is the consistency boundary for a unit of business work**. Instead of creating a separate transaction for each `save()` call, we usually place **one transaction at the application service layer** wrapping all changes that must succeed or fail together.

Here is the core principle:

> Changes within the **same database transaction** that the business logic considers one atomic action must execute under **the same commit/rollback boundary**. For emails, HTTP APIs, message brokers, or independent databases, dedicated coordination mechanisms are required; an ordinary JPA transaction cannot commit all those resources by itself.

This lesson walks through defining transaction boundaries from business logic, structuring JPA/Spring code, handling errors, locking under contention, verifying rollbacks, and designing effects outside the database.

---

## 1. Running Problem: Placing an Order and Reserving Inventory

Suppose a customer orders two items:

- 2 copies of book `JAVA-101`.
- 1 copy of book `DB-201`.

The system needs to:

1. Verify the customer is active and the products are sellable.
2. Check available inventory for **all** line items.
3. Decrement/reserve inventory for each product.
4. Create `PurchaseOrder` and `OrderLine`s.
5. Write an `OutboxEvent` announcing "order created," for a worker to publish after commit.

Business rule: **no valid order may reserve only part of its inventory**. If the second item is out of stock, every database change of the request must be undone.

The desired transaction:

~~~text
API: POST /orders
        |
        v
Application service: placeOrder(command)
        |
        +-- validate customer
        +-- lock/check inventory JAVA-101
        +-- lock/check inventory DB-201
        +-- update inventory for both
        +-- create PurchaseOrder and OrderLines
        +-- write outbox event
        |
        +-- if all valid: COMMIT
        |
        +-- on any required error: ROLLBACK
        |
        v
Worker processes outbox after commit
        |
        +-- send notifications / call external systems
~~~

Key point: **sending emails or calling a payment gateway does not belong inside the database transaction's atomicity**. Writing the intent to publish a notification into an outbox is a database change and can commit alongside the Order.

### 1.1. Correct and Incorrect States

Suppose initial inventory:

| Product | Available Before Request | Ordered Quantity |
|---|---:|---:|
| JAVA-101 | 5 | 2 |
| DB-201 | 3 | 1 |

On success:

| Component | After Commit |
|---|---|
| `inventory(JAVA-101)` | 3 remaining |
| `inventory(DB-201)` | 2 remaining |
| `purchase_orders` | 1 new order |
| `order_lines` | 2 rows with matching quantities |
| `outbox_events` | 1 pending event |

When DB-201 has only 0 left and backorders are disallowed:

| Component | After Rollback |
|---|---|
| `inventory(JAVA-101)` | Still 5 |
| `inventory(DB-201)` | Still 0 |
| `purchase_orders` | No new order for request |
| `order_lines` | No new lines for request |
| `outbox_events` | No new event for request |

If the service created Order in Transaction A, reserved JAVA-101 in Transaction B, and tried reserving DB-201 in Transaction C, already committed steps **would not automatically roll back** when the later step fails. Therefore transaction boundaries must derive from **which set of changes must succeed together**.

---

## 2. What Does a Transaction Protect?

The ACID properties are commonly used to explain transactions:

| Property | Meaning for the Order Placement Example |
|---|---|
| **Atomicity** | Creating the order, updating inventory, and writing the outbox in one transaction: commit all or roll back all |
| **Consistency** | Constraints and business invariants must hold before/after commit, e.g., never having negative inventory |
| **Isolation** | Two requests ordering the same product must not both rely on stale inventory to oversell |
| **Durability** | After commit succeeds, data must be retained by the DBMS per storage guarantees |

Do not assume "having `@Transactional`" makes all business invariants automatically hold. Transactions provide the framework; the application still needs:

- Database constraints: `NOT NULL`, `UNIQUE`, FK, `CHECK`.
- Business conditions: active customer, sellable products, valid quantities.
- Concurrency mechanisms: optimistic locking, pessimistic locking, or atomic conditional SQL.
- External side-effect handling: outbox, idempotency, saga if needed.

### 2.1. Technical Units Differ from Business Units

There are two ways to view "one transaction":

1. **One SQL statement**: e.g., updating one product's inventory.
2. **One business action**: e.g., creating a multi-line order, decrementing stock, and writing an outbox record.

One business action can require **multiple SQL statements**, yet they still belong inside one database transaction.

Conversely, never stretch the entire customer journey from viewing a cart to shipping delivery into one hours-long database transaction. Large journeys must split into **stateful business steps**, each with short transactions and explicit state transition rules.

### 2.2. Criteria to Identify Changes That Must Share a Transaction

Ask:

- If the second operation fails, is the first operation allowed to exist?
- If only some rows update successfully, is the data still valid?
- Do the changes use the same database and transaction manager?
- Which conditions must hold at commit time under concurrent load?
- Are there side effects that cannot roll back with the database?

If business rules dictate "A and B must commit together or roll back together" **and A/B share the same database transaction resource**, that is a clear sign they require one encompassing transaction boundary.

---

## 3. JPA Persistence Context and Transaction Are Not the Same Thing

The **persistence context** tracks managed entities and synchronizes edits via dirty checking. The **transaction** decides whether database changes commit or roll back together.

Example:

~~~java
entityManager.getTransaction().begin();

Inventory javaStock =
    entityManager.find(Inventory.class, "JAVA-101");

javaStock.reserve(2);

entityManager.persist(order);

entityManager.getTransaction().commit();
~~~

Here:

- `javaStock` is a managed entity in the context.
- `reserve(2)` mutates the entity's Java state.
- `persist(order)` places the new Order into the persistence context.
- The provider may emit `UPDATE`/`INSERT` at flush, or earlier depending on mapping.
- **Transaction commit succeeding** is what confirms all database changes.

There can be many managed entities in one context; that does not mean their changes automatically commit if the transaction eventually rolls back.

### 3.1. persist(), flush(), and commit()

| Operation | Role | Guarantees Transaction Committed? |
|---|---|---|
| `em.persist(entity)` | Puts new entity into managed state, schedules save | No |
| Edit managed entity field | Dirty checking records change | No |
| `em.remove(entity)` | Marks entity for removal | No |
| `em.flush()` | Synchronizes pending operations via SQL | No |
| `tx.commit()` | Finishes transaction; flushes if needed | Yes if successful |
| `tx.rollback()` | Undoes uncommitted database changes | No |

An easily confused example:

~~~java
tx.begin();

Order order = createOrder();
em.persist(order);

em.flush(); // May have already sent INSERT.

if (somethingFailed) {
    tx.rollback(); // That INSERT is not committed.
}
~~~

Flush does not "lock in" half of the work. If the transaction rolls back, already flushed SQL also rolls back per DB transaction guarantees.

### 3.2. An Allocated ID Does Not Mean Data Persists Durably

With SEQUENCE, an ID can be allocated before INSERT. With IDENTITY, Hibernate may INSERT early to get the ID. Neither changes the conclusion: **a non-null ID and executed SQL do not prove commit succeeded**.

Never publish "order placed successfully" externally solely based on `order.getId() != null`.

---

## 4. Placing Transaction Boundaries at the Application Service Layer

Common architecture:

~~~text
Controller
    |
    v
Application Service
    |  @Transactional
    +--> Domain validation
    +--> EntityManager / Repository
    +--> Entity business methods
    +--> Outbox persistence
    |
    v
Commit / rollback
    |
    v
Controller returns result
~~~

The business service knows which entities a use case must change. A single repository usually only knows how to access one dataset, not the full rules of "valid order placement."

Therefore the transaction boundary usually lives on a **public application service method** representing a meaningful action such as:

- `placeOrder(...)`.
- `transferMoney(...)` within the same ledger/database.
- `approveRequest(...)` updating status and creating approval history.
- `assignEmployeeToProject(...)` updating assignments and related quotas.
- `reserveStock(...)` for an order.

Do not wrap each repository call in its own separate transaction merely because it performs a write.

### 4.1. Incorrect Example: Multiple Commits for One Request

~~~java
public void placeOrder(Command command) {
    orderService.createOrder(command);        // Commits transaction A.
    inventoryService.reserve(command);        // Commits transaction B.
    notificationService.recordEvent(command); // Commits transaction C.
}
~~~

If transaction B or C fails, already committed transactions do not automatically undo. This model fits only when business rules allow **independent steps** with explicit recovery/compensation workflows.

### 4.2. Correct Example Using One Database Transaction

~~~java
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    // Validate customer.
    // Reserve inventory.
    // Create order and lines.
    // Write outbox event.
    // On mandatory error: throw exception to roll back.
    return orderId;
}
~~~

When using a Spring transaction manager over the same `EntityManagerFactory`/datasource, repositories and EntityManager join the active transaction under standard configuration. Only when **the transactional method finishes and commits cleanly** is the controller call considered complete.

Important: annotations do not alter technical database capabilities. If services write across independent databases/transaction managers, a simple `@Transactional` does not automatically create cross-system atomicity.

---

## 5. Designing a Consistent Model for Order Placement

To keep the example clear, we use four data components:

1. `Customer`: active customer.
2. `Inventory`: stock per SKU.
3. `PurchaseOrder` and `OrderLine`: order and line items.
4. `OutboxEvent`: event awaiting worker publication after commit.

In this example, classes share the same persistence unit and tables reside in **one transactional database**.

### 5.1. Basic Database Constraints

PostgreSQL example:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    active BOOLEAN NOT NULL
);

CREATE TABLE inventory (
    sku VARCHAR(40) PRIMARY KEY,
    available BIGINT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_inventory_available
        CHECK (available >= 0)
);

CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    request_id VARCHAR(120) NOT NULL,
    customer_id BIGINT NOT NULL
        REFERENCES customers(id),
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT uq_purchase_orders_request UNIQUE (request_id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id UUID NOT NULL
        REFERENCES purchase_orders(id),
    sku VARCHAR(40) NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    event_type VARCHAR(80) NOT NULL,
    aggregate_id UUID NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    published_at TIMESTAMP WITH TIME ZONE
);
~~~

`UNIQUE(request_id)` forms the basis for **idempotency**: a business request is identified by a unique request key, preventing duplicate orders on retries.

`CHECK (available >= 0)` is a data safety net, though by itself it does not replace locking strategies or atomic conditional decrements.

Depending on business logic, additional constraints may be needed such as preventing duplicate SKUs in one Order, valid status restrictions, outbox query indexes, and audit fields. The example focuses purely on transaction boundaries.

### 5.2. The Inventory Entity and Business Method

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "inventory")
public class Inventory {

    @Id
    @Column(length = 40)
    private String sku;

    @Column(nullable = false)
    private long available;

    @Version
    private long version;

    protected Inventory() {}

    public String getSku() {
        return sku;
    }

    public long getAvailable() {
        return available;
    }

    public void reserve(long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than 0"
            );
        }

        if (available < quantity) {
            throw new InsufficientStockException(sku);
        }

        available -= quantity;
    }
}
~~~

Business exception:

~~~java
public class InsufficientStockException
        extends RuntimeException {

    public InsufficientStockException(String sku) {
        super("Insufficient stock for SKU: " + sku);
    }
}
~~~

Calling `reserve()` modifies a managed entity. **There is no need to call `save(inventory)` after each decrement** if it was loaded in the active persistence context. Hibernate synchronizes via dirty checking.

The `if (available < quantity) ...` check alone is not enough to prevent races between two transactions. We will use locking in the service and compare other options in the concurrency section.

### 5.3. Order and OrderLine Entities

To avoid depending on database ID generation timing, the example uses an **application-assigned** UUID as Order's primary key:

~~~java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @Column(name = "request_id", nullable = false, unique = true)
    private String requestId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(nullable = false, length = 30)
    private String status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(
        UUID id,
        String requestId,
        Customer customer,
        Instant createdAt
    ) {
        this.id = Objects.requireNonNull(id);
        this.requestId = Objects.requireNonNull(requestId);
        this.customer = Objects.requireNonNull(customer);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.status = "PLACED";
    }

    public void addLine(String sku, long quantity) {
        OrderLine line = new OrderLine(this, sku, quantity);
        lines.add(line);
    }

    public UUID getId() {
        return id;
    }
}
~~~

Order line:

~~~java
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

    @Column(nullable = false, length = 40)
    private String sku;

    @Column(nullable = false)
    private long quantity;

    protected OrderLine() {}

    public OrderLine(
        PurchaseOrder order,
        String sku,
        long quantity
    ) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        this.order = order;
        this.sku = java.util.Objects.requireNonNull(sku);
        this.quantity = quantity;
    }
}
~~~

`cascade = PERSIST` from Order to OrderLine fits because line items are created as part of the Order. Contrast that with cascading `REMOVE` to a shared catalog product—which could accidentally delete data needed by other orders.

Using UUIDs is not mandatory across all systems. If Order uses IDENTITY/SEQUENCE, ID acquisition and INSERT timing may differ, yet the **same transaction** principle remains unchanged.

### 5.4. The OutboxEvent Entity

~~~java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "outbox_events")
public class OutboxEvent {

    @Id
    private UUID id;

    @Column(name = "event_type", nullable = false, length = 80)
    private String eventType;

    @Column(name = "aggregate_id", nullable = false)
    private UUID aggregateId;

    @Column(nullable = false, columnDefinition = "text")
    private String payload;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "published_at")
    private Instant publishedAt;

    protected OutboxEvent() {}

    public static OutboxEvent orderPlaced(
        UUID orderId,
        Instant now
    ) {
        OutboxEvent e = new OutboxEvent();
        e.id = UUID.randomUUID();
        e.eventType = "ORDER_PLACED";
        e.aggregateId = orderId;
        e.payload = "{\"orderId\":\"" + orderId + "\"}";
        e.createdAt = now;
        return e;
    }
}
~~~

The JSON payload in the example is tiny and safe because it only holds a standard UUID. For complex payloads, use a properly configured JSON serializer, version event schemas, and never arbitrarily concatenate user-supplied strings.

---

## 6. Implementing the Use Case Inside One Spring `@Transactional`

Assume `Customer` is a JPA entity with `Long id`, an `isActive()` method, and all classes share the same persistence unit.

Command:

~~~java
import java.util.List;

public record OrderItemRequest(
    String sku,
    long quantity
) {}

public record PlaceOrderCommand(
    String requestId,
    Long customerId,
    List<OrderItemRequest> items
) {}
~~~

Service:

~~~java
import jakarta.persistence.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.time.Instant;
import java.util.*;

@Service
public class PlaceOrderService {

    @PersistenceContext
    private EntityManager em;

    private final Clock clock;

    public PlaceOrderService(Clock clock) {
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        validateCommand(command);

        Customer customer = em.find(
            Customer.class,
            command.customerId()
        );

        if (customer == null || !customer.isActive()) {
            throw new IllegalStateException(
                "Invalid customer"
            );
        }

        // Lock in consistent order to reduce deadlock risk.
        List<OrderItemRequest> sortedItems =
            command.items().stream()
                .sorted(Comparator.comparing(
                    OrderItemRequest::sku
                ))
                .toList();

        // All Inventory entities are managed in the same transaction.
        for (OrderItemRequest item : sortedItems) {
            Inventory inventory = em.find(
                Inventory.class,
                item.sku(),
                LockModeType.PESSIMISTIC_WRITE
            );

            if (inventory == null) {
                throw new IllegalArgumentException(
                    "SKU not found: " + item.sku()
                );
            }

            inventory.reserve(item.quantity());
        }

        Instant now = clock.instant();

        PurchaseOrder order = new PurchaseOrder(
            UUID.randomUUID(),
            command.requestId(),
            customer,
            now
        );

        for (OrderItemRequest item : sortedItems) {
            order.addLine(item.sku(), item.quantity());
        }

        // Cascade PERSIST saves the OrderLines.
        em.persist(order);

        // Event is written in the SAME transaction as Order/Inventory.
        em.persist(OutboxEvent.orderPlaced(
            order.getId(), now
        ));

        return order.getId();
        // Spring commits when method exits via transaction proxy.
    }

    private void validateCommand(PlaceOrderCommand c) {
        if (c == null || c.customerId() == null
                || c.requestId() == null
                || c.requestId().isBlank()
                || c.items() == null
                || c.items().isEmpty()) {
            throw new IllegalArgumentException(
                "Order placement request missing required info"
            );
        }

        Set<String> skuSet = new HashSet<>();

        for (OrderItemRequest item : c.items()) {
            if (item == null
                    || item.sku() == null
                    || item.sku().isBlank()
                    || item.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }

            if (!skuSet.add(item.sku())) {
                throw new IllegalArgumentException(
                    "Duplicate SKU in one request"
                );
            }
        }
    }
}
~~~

The example chooses a policy where **each SKU appears once** per command, avoiding quantity aggregation. Another design could normalize multiple lines with the same SKU into one line with overflow checks.

### 6.1. Why Is This a Proper Transaction?

In a standard Spring JPA setup, `placeOrder()` called through a Spring proxy will:

1. Start or join a transaction per `Propagation.REQUIRED`.
2. Use the persistence context/EntityManager bound to that transaction.
3. Hold pessimistic locks on Inventory rows during the transaction.
4. Mutate inventory through managed entities.
5. Persist Order, OrderLine, and OutboxEvent.
6. Flush required SQL, checking database constraints.
7. Commit if no error forces rollback.
8. Roll back on unhandled RuntimeException, flush/constraint errors, or rollback-only status.

No need to call `save()` on Inventory after `reserve()` since it is already managed. No need to open a new transaction for OutboxEvent. **All changes succeed together or fail together in one DB transaction.**

### 6.2. What If the Second Item Is Out of Stock?

Suppose JAVA-101 has 5, and DB-201 has 0. The service may:

- Load/lock JAVA-101.
- Decrement Java inventory from 5 to 3 on the managed entity.
- Load/lock DB-201.
- `reserve(1)` throws `InsufficientStockException`.

The exception exits the `@Transactional` method under Spring's default RuntimeException rollback rule. The uncommitted JAVA-101 inventory change rolls back; Order and OutboxEvent are neither created nor committed on this path.

Even if JAVA-101's SQL UPDATE had already flushed because the provider needed to, DB rollback still undoes that UPDATE.

### 6.3. Why Is a Unique requestId Needed?

If a client sends the exact same request twice, both could create new Orders even though each individual transaction is atomic. Transactions do not by themselves solve **request-level idempotency**.

`UNIQUE(request_id)` blocks two Orders with the same requestId at the database. When a duplicate request triggers a constraint violation, the failed transaction must roll back; the application can read back the committed Order by requestId in a **fresh transaction/context** and return its result after verifying the request belongs to the same user with identical content.

Never catch `ConstraintViolationException` and try to continue writing and committing inside the broken transaction.

---

## 7. Transaction Boundary Does Not Mean Stuffing Everything into One Giant Method

A use case can invoke multiple components:

~~~java
@Transactional
public UUID placeOrder(Command command) {
    Customer customer = customerPolicy.requireActive(command);
    reservationService.reserve(command);
    PurchaseOrder order = orderFactory.create(command, customer);
    orderRepository.persist(order);
    outboxRepository.append(OrderPlaced.from(order));
    return order.getId();
}
~~~

Collaborators can be separate services/domain objects/repositories, provided they:

- Share the same configured DB transaction resource.
- Do not open independent transactions against intent.
- Do not swallow exceptions so business failures lose their rollback signal.
- Do not perform side effects outside the DB before transaction confirmation, unless explicit recovery workflows exist.

Splitting code by responsibility aids readability, testing, and domain changes. **The transaction boundary sits at the use case; class/method boundaries are code organization.**

### 7.1. Where to Place Transactions?

| Location | Advantage | Limitation |
|---|---|---|
| Controller | Easy to see per endpoint | Couples transactions with HTTP/serialization, stretches tx and mixes layers |
| Per-operation repository | Easy per single operation | Does not span invariants across multiple repositories |
| **Application service use case** | Covers all changes needing atomicity; expresses business action | Must specify propagation and dependencies clearly |
| Entity / domain method | Centralizes business rule logic | Entities usually lack transaction managers; should not open DB transactions |
| Arbitrary event listener | Decouples features | Easily falls outside transaction or becomes un-rollbackable side effect |

In standard Spring/JPA applications, the **application service** is the most useful default choice. Not a rigid rule for every architecture, yet the easiest way to preserve consistency.

---

## 8. `@Transactional`: Default Rollback and Exceptions

In Spring, `@Transactional` usually rolls back when:

- An unhandled `RuntimeException` escapes the transaction scope.
- An `Error` fails the method.
- The transaction manager/provider marks the transaction rollback-only, e.g., persistence errors.

**Checked exceptions are not configured by default to roll back like RuntimeException** in many traditional Spring setups.

Example:

~~~java
@Transactional
public void process() throws BusinessCheckedException {
    updateInventory();
    throw new BusinessCheckedException("Business failure");
}
~~~

If `BusinessCheckedException` is a checked exception, do not assume Spring automatically rolls back across every version/configuration. Declare:

~~~java
@Transactional(rollbackFor = BusinessCheckedException.class)
public void process() throws BusinessCheckedException {
    updateInventory();
    throw new BusinessCheckedException("Business failure");
}
~~~

Or use `rollbackFor = Exception.class` if that is the service layer's deliberate policy.

Do not blindly configure rollback for every exception without evaluation: sometimes external read errors or non-critical signals still permit work to commit, though that must be an intentional design.

### 8.1. Swallowing Exceptions Can Lead to Unintended Commits

Dangerous example:

~~~java
@Transactional
public void placeOrder(Command c) {
    reserveStock(c);

    try {
        persistOrder(c);
    } catch (RuntimeException ex) {
        log.warn("Failed to create order", ex);
    }

    // Method exits normally:
    // Spring may try to commit earlier changes.
}
~~~

If the exception is caught and does not escape, the transaction interceptor may receive no rollback signal. Yet a JPA error may have already marked the transaction rollback-only, causing `UnexpectedRollbackException` at commit. **Never rely on either behavior as a consistent policy.**

When an error invalidates the entire use case:

- Throw an exception so the transaction rolls back; or
- If catching to add context, rethrow an appropriate exception; or
- Mark rollback-only via the transaction API when clearly justified and consequences are understood.

Exception-wrapping example:

~~~java
@Transactional
public void placeOrder(Command c) {
    try {
        reserveStock(c);
        persistOrder(c);
    } catch (PersistenceException ex) {
        throw new OrderCreationException(
            "Unable to create order", ex
        );
    }
}
~~~

`OrderCreationException` should be a `RuntimeException` to follow default rollback rules. Never catch a DB error and keep using the broken EntityManager as if nothing went wrong.

### 8.2. Commit Exceptions Occur After the return Line

A `@Transactional` method can execute up to `return orderId` with no exception inside its body, yet a flush/constraint failure surfaces **when the transaction interceptor commits afterwards**.

Thus, if the controller called the method through a proxy and received a normal result, commit completed on that call; if commit fails, the exception propagates out of the service call.

Never emit a success notification from inside the method just because execution reached the final line. For non-DB actions, use an outbox or appropriate post-commit mechanisms.

---

## 9. Propagation: REQUIRED, REQUIRES_NEW, and Transaction-Splitting Risks

Spring defines propagation to decide which transaction a method joins.

### 9.1. REQUIRED — Usually the Right Choice

~~~java
@Transactional(propagation = Propagation.REQUIRED)
public void reserveInventory(...) {
    // ...
}
~~~

`REQUIRED` is `@Transactional`'s default. If the caller already has a transaction, the method joins it; otherwise, it starts a new one.

Use case:

~~~text
PlaceOrderService.placeOrder() [T1]
    |
    +-- reserveInventory() [joins T1]
    +-- saveOrder()        [joins T1]
    +-- appendOutbox()     [joins T1]
    |
    +-- COMMIT T1 or ROLLBACK T1
~~~

This structure gives all DB changes of the use case a single commit boundary.

### 9.2. REQUIRES_NEW — Splitting into an Independent Transaction

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordSomething(...) {
    // ...
}
~~~

When genuinely called via a transaction proxy, Spring suspends the current transaction and starts a new one (if the transaction manager supports it).

~~~text
placeOrder [T1]
   |
   +-- recordSomething [T2 - REQUIRES_NEW]
   |      |
   |      +-- COMMIT T2
   |
   +-- error occurs
   +-- ROLLBACK T1

Result: T2 may have committed even though T1 rolled back.
~~~

This **breaks shared atomicity** if T2's work is a mandatory part of Order. For instance, writing Outbox with `REQUIRES_NEW` can commit the event while Order rolls back—consumers then look up a nonexistent Order.

`REQUIRES_NEW` is useful when business rules **intentionally require an independent record**, such as an audit logging "login attempted" that must persist even if the login transaction fails. Still, recognize clearly that these are **two transactions with independent outcomes**.

### 9.3. NESTED and Savepoints

`Propagation.NESTED` can map to a savepoint of the active transaction in supporting transaction managers/resources. However, NESTED support is uneven across JPA transaction managers and JDBC/JPA combinations.

Do not use NESTED as a default way to split a use case into independently rollbackable steps, especially given JPA persistence context synchronization vs JDBC savepoints. If savepoints are genuinely required, verify transaction manager, driver, flush/clear behavior, and provider semantics.

### 9.4. Self-Invocation Prevents `@Transactional` from Applying

Example:

~~~java
@Service
public class OrderService {

    public void endpointEntry(Command c) {
        createTransactionally(c); // Direct call on same instance.
    }

    @Transactional
    public void createTransactionally(Command c) {
        // ...
    }
}
~~~

In standard Spring AOP proxy setups, a call from one method to another **on the same instance** bypasses the proxy. Thus the called method's annotation may not apply as expected.

Place transactions on public methods invoked from another bean through the Spring proxy, or structure services to match the transaction manager. Never rely on `@Transactional` on `private` methods or internal calls in default proxy mode.

---

## 10. Concurrency: One Transaction Does Not Prevent Overselling by Itself

Suppose Inventory has only 1 unit left. Two requests each order 1 unit:

~~~text
Transaction A                      Transaction B
----------------------------------------------------------
Read available = 1
                                   Read available = 1
Check sufficient
                                   Check sufficient
Decrement to 0
                                   Decrement to 0
COMMIT
                                   COMMIT
~~~

Without proper locking/versioning/atomic updates, two Orders can both be created even though only 1 item existed. This risks **lost updates or overselling** depending on how the ORM emits SQL and DB isolation.

**Atomicity** ensures each transaction commits cleanly. **Isolation and concurrency control** must be designed so concurrent transactions cannot jointly violate business invariants.

### 10.1. Option A: PESSIMISTIC_WRITE Inside the Transaction

This is what the sample service uses:

~~~java
Inventory inventory = em.find(
    Inventory.class,
    sku,
    LockModeType.PESSIMISTIC_WRITE
);

if (inventory == null) {
    throw new IllegalArgumentException("SKU does not exist");
}

inventory.reserve(quantity);
~~~

A DBMS supporting pessimistic row locking coordinates locks with transactions. The second request may wait until the first commits/rolls back and then proceed against updated state per DB locking and isolation policies.

Points to note:

- Requires an active transaction.
- Locks can cause waiting, timeouts, or deadlocks.
- Dialects differ in exact SQL/semantics.
- Locking multiple SKUs in a consistent order (e.g., ascending by SKU) reduces deadlock risk without completely eliminating it.
- Keep transactions short; avoid waiting on external HTTP APIs or heavy work while holding locks.

### 10.2. Option B: Optimistic Locking with `@Version`

Inventory entity has:

~~~java
@Version
private long version;
~~~

When two transactions load the same version, the later-committing update can encounter `OptimisticLockException` if the version changed.

Flow:

~~~text
A reads available=1, version=7
B reads available=1, version=7

A updates available=0, version=8 -> COMMIT
B tries updating based on version=7
    -> optimistic conflict -> ROLLBACK
~~~

Do not just add `@Version` and ignore handling. The service must decide whether to retry or notify out-of-stock/changed data. When retrying, **reload inventory and re-check all conditions in a fresh transaction**.

Optimistic locking fits when conflicts are rare and holding long row locks is undesirable. Pessimistic locking can fit high-contention SKUs where serializing per-SKU updates is preferred.

### 10.3. Option C: Atomic Conditional UPDATE

Another option lets the database check and decrement stock in **one SQL statement**:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

If the affected row count is 1, reserving succeeded. If 0, either the SKU does not exist or stock is insufficient (query/logic needed if distinguishing them).

Advantages:

- The database checks and decrements stock atomically.
- Reduces need to load entities and lock manually.
- Easy to structure small operations with clear contention conditions.

However, pay close attention:

- Bulk JPQL UPDATE or native SQL **does not automatically synchronize managed Inventory entities already in the persistence context**.
- If `@Version` exists, bulk DML does not automatically apply managed-entity versioning semantics unless explicitly handled in the statement.
- Check the row count and execute inside the same transaction as Order/Outbox.
- Manage flush/clear/refresh if the same context already loaded Inventory earlier.
- Even though each UPDATE is atomic, reserving multiple SKUs still needs an **encompassing transaction** to roll back all SKUs if one fails.

### 10.4. UNIQUE Constraints and Idempotency Are Also Concurrency Control

Two requests with the same `requestId` can both pass a prior check:

~~~java
if (!repository.existsByRequestId(requestId)) {
    // Both requests can reach here.
}
~~~

Only `UNIQUE(request_id)` in the database enforces uniqueness under contention. Checking existence before INSERT is only an optimization or error-message helper, never a replacement for constraints.

When hitting a unique conflict, roll back the transaction. To return the result for a retry request, look up the committed record in a fresh transaction, verify matching user/payload, and return its ID.

---

## 11. Should You Open a Transaction Before Calling a Payment Gateway?

Never default to opening a JPA transaction, locking Inventory, and then calling an HTTP payment API that may take seconds or time out.

Bad scenario:

~~~text
BEGIN DB TRANSACTION
  -> lock inventory
  -> create Order
  -> call payment provider via HTTP
       ... wait 10 seconds / timeout ...
  -> COMMIT or ROLLBACK
~~~

Problems:

- Holds DB connections, locks, and resources during network waits.
- Network timeouts do not tell you for sure whether the payment provider **charged the money or not**.
- Database rollback cannot undo a transaction already executed by the payment gateway.
- Increases deadlocks/lock waits and lowers throughput.
- Blind retries can create duplicate charges.

**A JPA transaction only covers resources coordinated by the transaction manager.** Regular HTTP requests, emails, or broker publishes do not join the atomic DB commit.

### 11.1. Splitting into Business Steps

A design approach:

~~~text
Step 1 — Short DB transaction
  Create Order(PENDING_PAYMENT)
  Reserve inventory
  Write outbox PaymentRequested
  COMMIT

Step 2 — Worker outside that transaction
  Read event
  Call payment provider with idempotency key
  Receive outcome / webhook

Step 3 — New DB transaction
  Validate legal state transition
  Transition Order -> PAID or PAYMENT_FAILED
  Emit follow-up event via outbox
  COMMIT

Step 4 — If failed/timed out per rules
  Release inventory or hold for review
  Record appropriate status/compensation
~~~

This is a **workflow/saga**, not a single database transaction stretched across the whole payment.

### 11.2. Compensation Is Not Database Rollback

Once Step 1 commits stock reservation and payment fails at Step 2, you cannot roll back the committed transaction. You need a **compensating transaction**:

- Transition Order to `PAYMENT_FAILED` or `CANCELLED`.
- Restore reserved stock per rules.
- Write related event/audit records.
- Prevent double-compensation via status checks and idempotency.

Compensation is a new business action, which itself can fail and require retries. It is **not strictly equivalent** to the ACID rollback of the original transaction.

---

## 12. Transactional Outbox for Events Needed After Commit

Suppose you want to publish an `OrderPlaced` event to a message broker. If you write:

~~~java
@Transactional
public UUID placeOrder(Command c) {
    PurchaseOrder order = createAndPersist(c);

    broker.publish(new OrderPlaced(order.getId()));

    return order.getId();
}
~~~

the two systems do not commit together:

- Publish succeeds yet database rolls back: broker has an event for a nonexistent Order.
- Database commits yet publish fails: Order exists while other systems miss the event.
- Publish times out: unsure whether broker received it.

### 12.1. What Does Outbox Solve?

Instead of publishing directly:

~~~java
@Transactional
public UUID placeOrder(Command c) {
    PurchaseOrder order = createAndPersist(c);

    em.persist(OutboxEvent.orderPlaced(
        order.getId(), Instant.now()
    ));

    return order.getId();
}
~~~

Order and OutboxEvent sit **in the same database transaction**. This ensures:

- If Order rolls back, the outbox event also rolls back.
- If commit succeeds, both Order and outbox event exist together.
- Workers can read events post-commit and publish with retry mechanisms.

Diagram:

~~~text
Application transaction
   |
   +-- INSERT orders
   +-- UPDATE inventory
   +-- INSERT outbox_events
   |
   +-- COMMIT
        |
        v
Outbox poller / CDC
        |
        +-- publish event
        +-- mark published
        +-- retry on error
~~~

### 12.2. Outbox Does Not Guarantee Exactly-Once Delivery by Default

A worker might:

1. Read event.
2. Publish to broker successfully.
3. Crash before marking `published_at`.

On the next run, the worker may republish the event. Therefore:

- Consumers must process **idempotently** by event ID or suitable key.
- Workers need retry/backoff and status tracking.
- Handle poison messages/dead-letters and monitor backlog.
- If multiple workers poll, use safe per-event claiming/locking, e.g., database-compatible `FOR UPDATE SKIP LOCKED`.
- Choose the mark-published moment clearly; DB and broker actions cannot be treated as one local JPA transaction.

Transactional outbox guarantees **the intent to publish is persisted with the business commit**. It does not turn the network/broker into a database transaction.

### 12.3. Why Is Publishing in a Simple `@AfterCommit` Not Always Enough?

Spring provides callbacks or `@TransactionalEventListener(phase = AFTER_COMMIT)`. It defers action until after commit, avoiding premature notifications when the DB rolls back.

However, if the process crashes right after commit before the callback runs, the event can be lost. When requirements demand **never losing events**, use a durable outbox; post-commit callbacks can serve as a supplementary optimization, not an outbox replacement across all reliability tiers.

---

## 13. Transaction Boundaries and Multiple Databases/Services

Distinguish three cases:

### 13.1. Multiple Repositories, One Database and Transaction Manager

Example:

~~~text
OrderRepository ----\
InventoryRepository -+---- same datasource / same DB transaction
OutboxRepository ----/
~~~

One service `@Transactional` can span all three repositories when JPA/transaction manager configuration aligns.

### 13.2. Two Independent Datasources or EntityManagerFactories

~~~text
OrderRepository -> Database A / TransactionManager A

InventoryRepository -> Database B / TransactionManager B
~~~

Simply placing `@Transactional` with manager A **does not guarantee** changes in Database B roll back with A. Atomicity across multiple transaction resources may require evaluating XA/JTA/two-phase commit or redesigning data/workflows.

Distributed transactions carry operational cost, availability trade-offs, and distinct failure modes. Never adopt them just to reuse `@Transactional` across DBs.

### 13.3. Independent Microservices

~~~text
Order Service -> Order DB
Inventory Service -> Inventory DB
Payment Service -> Payment Provider
~~~

A network service call does not join Order Service's local JPA transaction just because the calling Java method has `@Transactional`.

Usually you need workflows/sagas, outbox/inbox, idempotency, explicit states, timeouts, and compensation. Designing "one transaction for all changes" here means **a business workflow with controlled consistency**, not a single database transaction.

---

## 14. Do Not Make Transactions Too Long

Long transactions can:

- Tie up connection pools long-term.
- Hold row/table locks making other requests wait.
- Increase timeout and deadlock risks.
- Accumulate many managed entities in the persistence context, consuming RAM.
- Bloat transaction logs/WAL and make rollbacks expensive.
- Hold old snapshots, impacting vacuum/garbage collection on some DBMSs.
- Increase conflict probability as more data changes concurrently.

Yet **never split an atomic action into multiple unrecoverable commits merely to make transactions shorter**.

A sensible balance:

1. Validate pure Java input early outside the transaction if no DB/lock is needed.
2. Open the transaction only when starting steps requiring consistency.
3. Load and lock only the data needed.
4. Keep business logic concise.
5. Persist changes and outbox.
6. Commit promptly.
7. Handle email/HTTP/heavy reporting after commit or via workers.

### 14.1. Reading Outside a Transaction Can Make Decisions Stale

Example:

~~~java
// Read quantity outside transaction.
long available = inventoryService.getAvailable(sku);

// Many slow operations...

@Transactional
public void placeOrder(...) {
    if (available >= quantity) {
        // Data may have already changed by now.
    }
}
~~~

Business invariants depending on contested state must be **re-checked inside the transaction** under proper isolation/locking, or via atomic conditional SQL.

Structural validation can run outside transactions (blank strings, negative quantities, request formatting). However, conditions on stock, balances, and mutable state changed by concurrent requests must be protected inside the transaction.

---

## 15. Isolation Levels and Common Anomalies

Common isolation levels:

- `READ_COMMITTED`.
- `REPEATABLE_READ`.
- `SERIALIZABLE`.
- SQL also defines `READ_UNCOMMITTED`, though practical behavior depends on the DBMS.

Isolation names alone do not predict all behaviors: DBMSs differ in MVCC, predicate locking, serialization failures, and snapshots.

### 15.1. Lost Update

Two transactions read the same value and both write a new value, causing the earlier update to be overwritten. `@Version`, row locks, or atomic SQL solve this depending on the model.

### 15.2. Write Skew

Two transactions read a multi-row condition and edit **different rows**, breaking an overall invariant even though no single row suffered a lost update.

For example, two doctors on call, rule "at least one always on call." Each transaction sees the other on call and turns off its own status. Under some isolation levels, both commit leaving nobody on call.

Protecting **cross-row** invariants may require SERIALIZABLE, locking a coordinator row, or constraints/data designs enforcing the invariant.

### 15.3. Phantom / Predicate Conditions

One transaction checks "active orders below limit," while another inserts a new row before the first commits. `SELECT COUNT(*)` followed by INSERT is not always safe.

If a constraint cannot be expressed as a simple UNIQUE, you need locking/serialization or a dedicated counter row updated atomically.

### 15.4. SERIALIZABLE Does Not Mean No Retries Needed

In many DBMSs, SERIALIZABLE may abort a transaction with a serialization failure to prevent anomalies. The application must roll back and **retry the entire unit of work** in a fresh transaction if safe.

Do not catch a serialization error and merely rerun the last INSERT inside the broken transaction; all previously read conditions must be re-evaluated.

---

## 16. Retries: Repeat the Whole Use Case, Not an Arbitrary Fragment

Errors that may warrant retries:

- DB-detected deadlocks.
- Serialization failures.
- Optimistic locking conflicts.
- Lock timeouts in appropriate scenarios.
- Brief network blips where transaction outcomes need verification.

Errors that should not be retried:

- Currently insufficient stock.
- Nonexistent customer.
- Permanent business rule violations.
- Invalid payload.
- Unique conflict because another request already committed an unequal payload.

### 16.1. A Failed Transaction Must Be Terminated

If `flush()` hits a constraint error, the persistence context/transaction may be marked rollback-only. Never keep calling `save()` and trying `commit()` in that context.

Basic pattern:

~~~text
try attempt #1 in T1
   |
   +-- conflict / deadlock
   +-- ROLLBACK T1
   |
   v
bounded backoff
   |
   v
try attempt #2 in NEW T2
   |
   +-- reload data
   +-- re-check rules
   +-- commit or roll back
~~~

Retries must sit **outside** the transactional method so each attempt gets its own transaction. Placing retries inside a long transaction can re-run logic on stale data or inside a rollback-only transaction.

### 16.2. Idempotency When Uncertain Whether Commit Happened

Suppose the server committed Order successfully yet the HTTP connection dropped before the client got the response. The client resends the same `requestId`. Without idempotency, two orders could be created and inventory decremented twice.

Design:

- Client sends a unique `requestId` per order placement intent.
- Database enforces `UNIQUE(request_id)`.
- On duplicate request, service looks up the committed Order by requestId.
- Verify matching owner and payload/request details before returning the same result.
- Write event/outbox once per successful commit; consumers handle idempotently.

If a request has different content yet reuses the key, never silently return the old result as if it were the same action. That violates the idempotency contract.

### 16.3. Placing Retries at the Right Layer with `@Transactional`

In Spring AOP, use an outer wrapper invoking the `@Transactional` method per attempt. Pay attention to interceptor ordering between `@Retryable` and `@Transactional` if using Spring Retry so each retry truly opens a new transaction. Never assume default ordering and deploy to production unverified.

---

## 17. Validation and Operation Ordering Inside a Transaction

A transaction may express operations in a logical order different from actual SQL order:

~~~java
em.persist(order);
inventory.reserve(qty);
em.persist(outbox);
~~~

Hibernate can defer and reorder INSERT/UPDATE/DELETE statements in its action queue as long as mappings/dependencies are satisfied. Thus:

- Never rely on SQL running in exact Java method-call order.
- Constraints may throw errors at flush/commit instead of field edits.
- When logic needs already written data for native SQL/triggers, deliberate `flush()` may be needed.
- Never use `flush()` as a mini-commit.

### 17.1. When to Flush Explicitly?

Use `em.flush()` when:

- Unique/FK errors must surface before running a subsequent step in the same transaction.
- Pending SQL must sync before a dependent native operation.
- Testing database constraints explicitly.
- Controlled batch flushing during large imports.

Do not call `flush()` after **every entity** if it breaks batching and adds round-trips. Flush only per use-case consistency needs and ORM behavior.

### 17.2. Avoid Calling `em.clear()` Mid-Unit-of-Work Without Understanding It

`em.clear()` detaches all managed entities. Unflushed pending changes may be dropped unsynchronized. Even after flush, old Java objects are no longer managed; subsequent edits on them will not persist.

In small business transactions, `clear()` is usually unnecessary. In bulk imports, flush/clear by batch while accounting for FKs and per-batch rules.

---

## 18. Transactions in Java SE with `EntityTransaction`

Without Spring, the exact same principles apply. With a `RESOURCE_LOCAL` persistence unit:

~~~java
import jakarta.persistence.*;

public class TransferService {

    private final EntityManagerFactory emf;

    public TransferService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public void transfer(
        Long fromId,
        Long toId,
        long amount
    ) {
        if (amount <= 0 || fromId.equals(toId)) {
            throw new IllegalArgumentException(
                "Invalid money transfer"
            );
        }

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            // Lock accounts in a fixed ID order.
            long firstId = Math.min(fromId, toId);
            long secondId = Math.max(fromId, toId);

            Account first = em.find(
                Account.class,
                firstId,
                LockModeType.PESSIMISTIC_WRITE
            );

            Account second = em.find(
                Account.class,
                secondId,
                LockModeType.PESSIMISTIC_WRITE
            );

            if (first == null || second == null) {
                throw new IllegalArgumentException(
                    "Account does not exist"
                );
            }

            Account source =
                first.getId().equals(fromId) ? first : second;

            Account target =
                first.getId().equals(toId) ? first : second;

            source.debit(amount);
            target.credit(amount);

            em.persist(TransferAudit.record(
                fromId, toId, amount
            ));

            tx.commit();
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

The example assumes `Account` is an entity in the same database with `getId()`, `debit()`, `credit()` checking balance/overflow, and `TransferAudit.record()` creates a valid audit entity. This illustrates transaction boundaries; real monetary systems require stricter currency models, ledgers, idempotency, and accounting rules.

Notable points:

- `tx.begin()` runs before reading/locking and modifying balances.
- Both Accounts and Audit reside in the same transaction.
- If `debit()` or `credit()` fails, no half-transfer commits.
- Fixed locking order lowers deadlock risk.
- `finally` always closes the application-created EntityManager.
- Never split a transfer into one transaction debiting the sender and another crediting the receiver.

### 18.1. EntityManagerFactory and EntityManager

`EntityManagerFactory` is designed to be shared and produce EntityManagers. An `EntityManager` is not safe to share arbitrarily across threads/requests. Create or obtain EntityManager per unit of work, and close it if application-managed.

Never use a singleton EntityManager across concurrent transfers; that mixes persistence contexts and blurs transaction boundaries.

---

## 19. Common Design Mistakes

### Mistake 1 — Every `repository.save()` Commits Itself

If a business operation needs three changes to succeed together, never let each repository run an independent transaction expecting the outer method to roll them all back.

**Fix:** place the transaction at the application service and ensure repositories share the same transaction resource.

### Mistake 2 — Calling HTTP Payment While Locking the Database

HTTP timeouts can drag on, hold locks long, and fail to roll back payments already executed by the provider.

**Fix:** split into a multi-step workflow, outbox/idempotency/compensation.

### Mistake 3 — `@Transactional` on Private/Self-Invoked Methods

In normal Spring proxy setups, the annotation may not be intercepted.

**Fix:** place the boundary on a public method invoked via the bean proxy and verify actual propagation.

### Mistake 4 — Using `REQUIRES_NEW` for a Mandatory Outbox

If Outbox commits separately while Order rolls back, an event exists for a nonexistent order.

**Fix:** write Outbox in the **same transaction** as business changes.

### Mistake 5 — Catching Errors and Returning Success

If a mandatory step fails yet the exception is swallowed, the transaction may commit partial edits or fail at commit due to rollback-only.

**Fix:** throw appropriate errors, roll back cleanly, and never continue a broken context.

### Mistake 6 — Confusing Flush with Commit

`em.flush()` can emit SQL and assign IDs, yet the transaction can still roll back.

**Fix:** treat operations as durably succeeded only after commit, and manage side effects separately.

### Mistake 7 — Checking Stock Without Locking/Atomic Updates

Two transactions both see `available=1` and both sell one unit.

**Fix:** pessimistic locks, optimistic versions, or conditional `UPDATE`s checking affected row counts.

### Mistake 8 — Accessing Multiple Databases Yet Trusting One `@Transactional`

One transaction manager does not automatically coordinate other datasources or HTTP services.

**Fix:** explicitly design transactional resource boundaries; evaluate JTA/XA or sagas when truly required.

### Mistake 9 — Overly Long Transactions

Holding locks while generating PDFs, sending emails, calling REST APIs, or processing whole large files.

**Fix:** keep transactions short, defer external tasks, split batches/workflows with clear consistency rules.

### Mistake 10 — Retrying Inside a Rollback-Only Transaction

After a constraint/optimistic conflict, continuing with the same EntityManager to retry can fail or yield unreliable state.

**Fix:** roll back completely and retry in a fresh transaction with bounded attempts.

### Mistake 11 — Missing Idempotency Key

A client losing a response and retrying can create another order and decrement inventory a second time.

**Fix:** requestId/unique constraint, validate request contents, and return the committed action's result.

### Mistake 12 — Believing `@Version` Protects Every Invariant

`@Version` protects concurrent writes on properly versioned entities, yet does not enforce cross-row rules or handle bulk DML/external systems.

**Fix:** identify invariants and choose the right isolation/constraints/locking per case.

### Mistake 13 — Using `@Transactional` Tests Without Verifying Real Commits

Spring tests annotated with `@Transactional` usually roll back after each test by default. Tests may see entities in the persistence context without ever verifying actual commit succeeds.

**Fix:** test commit/rollback flows with dedicated transaction boundaries and fresh EntityManagers, and test constraints against a real database.

### Mistake 14 — Using Entity Graphs/Collections Without Controlling Lazy Loading

An overly broad transaction just to dodge `LazyInitializationException` can hide N+1 queries and hold long locks.

**Fix:** design fetch plans, DTOs, and proper access boundaries; never stretch transactions across HTTP serialization.

---

## 20. Testing Transaction Boundaries

To be confident a service executes all changes in one transaction, tests must inspect **database state after commit or rollback**, not just verify mocks were invoked N times.

### 20.1. Success Test

Setup:

- Valid Customer.
- JAVA-101 has 5.
- DB-201 has 3.

Call `placeOrder()` with 2 JAVA-101 and 1 DB-201. After the transaction commits:

- One Order with two OrderLines exists.
- Corresponding Inventory shows 3 and 2 remaining.
- One OutboxEvent is linked to that Order.
- `requestId` is unique.
- No direct broker send side effects ran inside the transaction.

Read back results with a fresh EntityManager/context or separate query after commit, avoiding reliance on in-memory managed objects.

### 20.2. Rollback Test When Second Product Lacks Stock

Setup:

- JAVA-101 has 5.
- DB-201 has 0.

Invoke order placement:

~~~java
assertThrows(
    InsufficientStockException.class,
    () -> placeOrderService.placeOrder(command)
);
~~~

After the call finishes and rolls back:

- JAVA-101 is still 5.
- DB-201 is still 0.
- No new Order/OrderLine exists for that requestId.
- No new OutboxEvent exists.
- No success notification was emitted.

Tests should run with real transactions, not just mocked InventoryRepositories. If the test method itself is `@Transactional` and auto-rolls back, explicitly verify the use case's boundary instead of confusing test rollback with service-exception rollback.

### 20.3. Unique requestId Error Test

Two requests with the same `requestId` sent close together:

- At most one Order commits for the key.
- Stock is not reserved twice as two independent orders.
- The unique-failing request rolls back and can read back the winning request's result in a fresh transaction.
- If payload differs for the same key, the system returns a conflict error per API contract.

### 20.4. Concurrency Test on the Same SKU

Use two real transactions and coordinate start times to simulate two buyers ordering quantities where stock only satisfies one. After both finish:

- No negative `available`.
- Total reserved never exceeds initial quantity.
- One or more requests may fail/time out depending on locking strategy and schedule.
- No Order succeeded without corresponding Inventory reservation.

Concurrency tests may require latches/barriers and a real database; in-memory H2 does not reproduce every locking detail of PostgreSQL/MySQL.

### 20.5. Outbox and Worker Tests

- When the Order transaction rolls back, Outbox has no event.
- On commit, Outbox has the event even before the worker runs.
- Worker crashes after publish yet before marking published: retry may republish; consumer does not duplicate side effects.
- When the broker has a transient outage, events are not lost and stay queued for retry.
- When an event has corrupt data, poison-message tracking and handling exist.

---

## 21. Transaction Design Checklist for a Use Case

Before marking a method `@Transactional`, clarify:

1. **What is one business action?** E.g., "place an order with N lines," not "save one entity."
2. **Which changes must not exist in isolation?** Must Order, Inventory, OrderLine, and Outbox commit together?
3. **Do all share the same DB transaction resource?** If not, design a workflow/distributed coordination.
4. **Which application service holds the boundary?** Is the method invoked through the transaction proxy?
5. **How short should the transaction stay?** Is it holding locks during network calls or heavy work?
6. **Which errors must roll back?** Checked/unchecked exceptions, `rollbackFor`, rollback-only, and commit exceptions.
7. **Is propagation suitable?** Mandatory steps should share the transaction, avoiding unintended `REQUIRES_NEW`.
8. **Which entities should be managed?** Use dirty checking and suitable cascades; avoid overusing `merge()/save()`.
9. **Which locks or constraints are needed?** UNIQUE, CHECK, FK, `@Version`, row locks, atomic conditional SQL.
10. **Which conditions can change concurrently?** Balances, inventory, limits, statuses, record counts.
11. **When are external effects triggered?** Outbox, idempotency, and post-commit handling.
12. **Can it be retried safely?** Retry the whole transaction, bounded backoff, check `requestId`.
13. **Is compensation needed?** If multiple steps commit independently or call payment providers.
14. **How is rollback tested?** Query DB post-transaction, test mid-flow failures and conflicts.
15. **How is production observed?** Transaction duration, lock waits, rollback counts, deadlocks, outbox backlog, retries, and latency.
16. **Do audit/history records have separate invariants?** Avoid hard deletes or untraceable compensations.
17. **Are client responses returned strictly after commit?** Never report success mid-transaction.
18. **Do all writers obey constraints?** Batch jobs, native SQL, admin tools, and other services can write to the DB too.

### 21.1. Quick Decision Diagram

~~~text
Does the use case need multiple changes?
          |
          v
Must the changes succeed/fail together?
       |                          |
       No                        Yes
       |                          |
       v                          v
Can split into            Share same DB transaction resource?
independent steps              |               |
with clear rules              Yes              No
                               |               |
                               v               v
                     One @Transactional     Saga/outbox/inbox,
                     at service boundary    distributed coordination
                               |
                               v
                     Define concurrency:
                     locks / @Version / constraints
                               |
                               v
                     Write changes and outbox
                               |
                               v
                     Commit or roll back completely
~~~

Not every use case "involving multiple entities" requires holding one long transaction. What matters are the **invariants requiring protection at the commit boundary** and **the scope of resources the transaction manager can actually coordinate**.

---

## 22. Applied Exercises

### Exercise 1 — Multiple save() Calls Yet One Transaction

A service creates Order, updates Inventory, and adds Audit via three repositories. Each repository has a `save()` method.

Question: Can calling three `save()` methods back-to-back guarantee all roll back together? Where should the transaction boundary sit?

**Hint:** One application service method representing the use case should carry `@Transactional`; repositories must join the same DB transaction.

### Exercise 2 — Second Product Out of Stock

A customer orders products A and B. A has 10 left, B has 0. Code decrements A first and then throws an exception processing B.

Question: What should A's state be after rollback? Why shouldn't you commit after each order line?

**Hint:** A stays 10, because all order lines form one atomic order placement action.

### Exercise 3 — REQUIRES_NEW Creating an "Orphaned" Outbox

Create Order in Transaction T1, write Outbox via `REQUIRES_NEW` in T2, and then T1 rolls back.

Question: What remains in the database? Why does this violate "emit events only for committed Orders"?

**Hint:** T2 may have committed Outbox even though T1 rolled back. Outbox must join the business transaction.

### Exercise 4 — Payment Outside the Database

A service opens a transaction, decrements stock, and calls a payment gateway. The gateway times out. Are you sure the payment was not processed? Does DB rollback refund the money?

**Hint:** No. You need a dedicated payment step with idempotency keys, webhooks/status tracking, outbox, and business compensation.

### Exercise 5 — Two Buyers Ordering the Last Item

Inventory `available=1`. Two transactions both try to decrement 1. Design two solutions:

- `PESSIMISTIC_WRITE`.
- Atomic conditional SQL update with affected row count.

Explain why checking `available >= 1` in memory alone is insufficient.

### Exercise 6 — Checked Exceptions

A `@Transactional` method updates Inventory and throws a checked exception. Explain how default rollback can differ from `RuntimeException` and how to use `rollbackFor` when rollback is genuinely required.

### Exercise 7 — Swallowing Exceptions

A method catches `RuntimeException` from `reserveStock()`, logs the error, and returns a fake Order ID. Why is this dangerous? List two outcomes that can happen at commit: partial changes committing or a rollback-only error.

### Exercise 8 — Idempotency When Response Is Lost

The server commits Order successfully yet the client misses the HTTP response. The client retries with the same `requestId`. Design how to avoid decrementing stock twice and return the already created Order's result.

**Hint:** unique `requestId` in DB, look up in a fresh transaction on duplicate key, verify payload and owner.

### Exercise 9 — Bulk UPDATE and Persistence Context

Inside a transaction, a service loads a managed Inventory, then uses native SQL to decrement stock directly in the DB. Why might `inventory.getAvailable()` be stale? How do you avoid a later flush overwriting or using wrong data?

### Exercise 10 — Testing Real Rollback

Design an integration test:

- Start with stock A=5, B=0.
- Call `placeOrder(A=1, B=1)`.
- Assert the exception.
- Use a fresh transaction/context to read Inventory, Order, and Outbox.
- Confirm all three reflect a complete rollback.

Why is `verify(mockRepository).save(...)` alone insufficient to prove atomicity?

---

## 23. Key Takeaways

- **Transaction boundaries should follow a business action**, not individual SQL statements or individual repositories.
- **Atomicity** means mandatory changes within the same DB transaction commit together or roll back together.
- **Persistence contexts** track entities; **transactions** decide commit boundaries. `flush()` is not `commit()`.
- In Spring/JPA, an **`@Transactional` application service method** is usually the right place to coordinate an entire use case.
- `Propagation.REQUIRED` lets collaborators join the active transaction; `REQUIRES_NEW` creates independent commit outcomes and can break atomicity if misused.
- **Spring's default rollback typically applies to RuntimeException/Error**; checked exceptions need appropriate policy settings. Never swallow mandatory errors.
- **A transaction does not automatically prevent overselling/lost updates**; use constraints, optimistic/pessimistic locking, or conditional `UPDATE`s matching invariants.
- **Lock multiple rows in a consistent order**, keep transactions short, and define timeout/deadlock policies.
- **Never call HTTP payment gateways, send emails, or publish to brokers directly inside long transactions** expecting database rollback to undo external side effects.
- **Transactional outbox** records event-publishing intent alongside the business commit; workers publish post-commit and consumers handle duplicates when needed.
- **Multiple DBs/microservices** do not automatically join a local JPA transaction; use sagas/compensation or proper distributed coordination.
- **Retries must start a fresh transaction**, re-evaluate business conditions, and guard idempotency with unique constraints.
- **Test transactions against database state after commit/rollback**, including mid-use-case failures and concurrent contention.

**Conclusion:** Proper transaction design starts by defining **what must be true after a business action finishes**. Within a single database, group all related changes under one transaction, control concurrency, and treat the action as succeeded only after commit. When workflows cross database boundaries, do not try stretching one `@Transactional` over HTTP/brokers; use business states, outboxes, idempotency, and compensation to maintain consistency transparently.
