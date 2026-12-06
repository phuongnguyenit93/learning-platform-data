# Designing Business Methods Based on Actual Entity State in JPA

## 1. The Problem: What State Is the Entity In, and What Does the Business Allow?

When working with **Data Persistence / Relational Access / ORM / JPA**, an entity has **two different kinds of state** that developers often confuse:

1. **JPA lifecycle state** (*persistence lifecycle state*): is the object **new/transient**, **managed**, **detached**, or **removed** with respect to a persistence context?
2. **Business state**: is the order **DRAFT**, **PLACED**, **PAID**, or **CANCELLED**, and which actions are permitted?

These two kinds of state are conceptually independent. An order with `status = PLACED` can be **managed** in the current transaction, **detached** after the entity manager closes, or freshly retrieved in another persistence context. Conversely, an entity being **managed** does not mean business rules allow the user to edit, confirm, or cancel it.

Example:

```text
                   JPA Lifecycle State
        +------------+----------+----------+---------+
        | New        | Managed  | Detached | Removed |
        +------------+----------+----------+---------+
                ^          ^          ^          ^
                |          |          |          |
   Business     | DRAFT    | DRAFT    | DRAFT    | DRAFT
   state        | PLACED   | PLACED   | PLACED   | PLACED
                | PAID     | PAID     | PAID     | PAID
                | CANCELLED| CANCELLED| CANCELLED| CANCELLED
```

The diagram only illustrates that these are **two different dimensions of information**, not that every combination is a valid operation in an application.

Suppose an order object has a method:

```java
order.place();
```

A good design must answer simultaneously:

- **Per business rules:** only an order in `DRAFT` with valid order lines can be placed.
- **Per JPA:** if the new state needs to be saved, the object must be persisted in an appropriate transaction, or be a managed entity dirty-checked by the provider.
- **Per actual data:** did someone else cancel or place the order already? Is there a mechanism to detect stale state and update conflicts?
- **Per permissions:** is the requester allowed to place this order? This is usually enforced by the service/application layer before calling the domain method.

The goal is not to turn entities into arbitrary bags of setters, but to build **business methods expressing real actions**, enforcing invariants, and invoked within a clearly organized persistence lifecycle.

## 2. Reviewing the Four Entity Lifecycle States in JPA

### 2.1. New / Transient

A **new** entity is a Java object not yet managed in a persistence context:

```java
PurchaseOrder order = new PurchaseOrder(customerId);
```

At this point, the object may already have `status = DRAFT` and a list of order lines, yet **JPA is not tracking** its changes yet. Calling a domain method on a new entity can be completely valid:

```java
order.addLine("BOOK-001", 2, new BigDecimal("120000.00"));
```

However, no data is automatically written to the database just because the Java object changed.

### 2.2. Managed

After persisting or finding within an appropriate persistence context:

```java
em.persist(order);
// Or:
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
```

the entity can be in the **managed** state. The provider tracks state to synchronize changes to the database via *dirty checking* at flush/commit.

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.place();

// Not necessarily required to call em.merge(order).
// The provider can detect status changed at flush/commit.
```

This only holds when the operation executes inside an appropriate context/transaction. Being a managed entity outside a transaction does not mean any change has been committed.

### 2.3. Detached

A **detached** entity has the identity of an existing entity yet is no longer managed in the context currently in use. Example:

```java
EntityManager em = emf.createEntityManager();
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.close();

// order is still a living Java object,
// yet no longer managed by the closed entity manager.
order.cancel("Customer requested cancellation");
```

Calling `cancel()` can change `status` on the Java object, yet does not automatically write to the database. This easily causes bugs if an application stores entities in an HTTP session, a custom cache, or passes entities across layers assuming every edit is saved by JPA.

### 2.4. Removed

When a managed entity is marked for deletion:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.remove(order);
```

It enters the **removed** state in the persistence lifecycle. SQL `DELETE` is usually executed when synchronizing changes, depending on transaction and provider.

**Removed is not synonymous with `status = CANCELLED`.** Canceling an order is usually a **business state transition** where the record must still be kept for auditing or lookup. `em.remove()` requests deleting the entity data from the persistence store; that is a different decision.

### 2.5. Basic Lifecycle Diagram

```text
 new / transient
       |
       | em.persist(entity)
       v
    managed ----------------------> removed
       |          em.remove(entity)   |
       |                              | flush / commit -> DELETE SQL
       |
       | em.detach(entity) / em.clear()
       | em.close() / context ends
       v
    detached
       |
       | em.merge(detached)
       |   -> returns managed instance
       |      (does not turn detached itself into managed)
       v
    new or existing managed instance in context
```

The diagram is a simplified learning model. SQL execution timing, how providers generate identifiers, rollback handling, and container lifecycles also depend on the actual transaction/context.

## 3. Do Not Use `id != null` to Infer an Entity Is Managed

An anti-pattern:

```java
public void saveOrder(PurchaseOrder order) {
    if (order.getId() == null) {
        em.persist(order);
    } else {
        // Assumes having an ID means it is managed.
        order.place();
    }
}
```

It is wrong because **identity and managed status are two distinct concepts**:

- A new entity can use an **application-assigned ID**, so `id != null` even before being persisted.
- A persisted entity can be **detached**, so it still has `id != null` yet changes are not tracked.
- An entity using auto-generated keys may not have an ID right before the provider allocates the key.
- An external object with an `id` matching an existing row does not mean it is managed or reflects current data.

When you need to check accurately whether an object is managed by a **specific EntityManager**, JPA provides:

```java
boolean managedByThisContext = em.contains(order);
```

`em.contains(order)` checks the relationship with the **current persistence context**, not a global question of "has this object ever been saved?". If it returns `false`, the object may be new, detached, or in another situation; a false result alone does not distinguish the full lifecycle.

In business design, it is usually better for the **service to ensure the entity is fetched and operated on inside a transaction**, rather than having domain methods ask an `EntityManager` whether they are managed.

## 4. Distinguishing Lifecycle State from Business State

Take an order as an example:

```java
public enum OrderStatus {
    DRAFT,
    PLACED,
    PAID,
    CANCELLED
}
```

Business status expresses rules:

- `DRAFT`: order lines can be added/edited, not yet formally placed.
- `PLACED`: placed, lines cannot be arbitrarily added, awaiting payment.
- `PAID`: paid; cannot use normal order cancellation to reverse a financial transaction.
- `CANCELLED`: canceled; cannot be paid or have lines added.

The exact same entity can pass through JPA states:

| Scenario | JPA Lifecycle | Business Status |
|---|---|---|
| `new PurchaseOrder(...)` | New | DRAFT |
| `em.persist(order)` in transaction | Managed | DRAFT |
| `order.place()` on managed entity | Managed | PLACED |
| Closing entity manager after commit | Detached | PLACED |
| New entity manager `find(id)` | Managed in new context | PLACED |
| `order.markPaid(...)` and commit | Managed during operation | PAID |
| Closing context | Detached | PAID |
| `em.remove(order)` | Removed | May still be PAID in Java object, yet marked for deletion |

Do not design like this:

```java
// Wrong: inferring lifecycle from business enum.
if (order.getStatus() == OrderStatus.DRAFT) {
    // Concluding order is not persisted yet.
}
```

A `DRAFT` order can perfectly well already be saved in the database. Similarly, `PLACED` does not guarantee the entity is currently managed.

**Design rule:** domain methods govern **business state transitions**; application services/repositories and transaction managers govern **how to operate properly within the JPA lifecycle**.

## 5. Designing Action-Oriented Methods Rather Than Exposing Status Setters

### 5.1. Public Setters Create Shortcuts That Break Invariants

Weak design:

```java
@Entity
public class PurchaseOrder {
    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    public void setStatus(OrderStatus status) {
        this.status = status;
    }
}
```

Any code can call:

```java
order.setStatus(OrderStatus.PAID);
```

even when the order has not been placed, has no products, or has not been paid. A setter does not explain **why** status changed and does not protect **transition preconditions**.

### 5.2. Business Methods with Intention-Revealing Names

Better design:

```java
order.addLine(...);
order.place();
order.markPaid(paymentReference);
order.cancel(reason);
```

Each method is expected to:

1. Check whether the current state allows the action.
2. Validate inputs, invariants, and business preconditions within the entity's responsibility.
3. Update all necessary attributes in **one consistent unit**.
4. Not arbitrarily connect to the database or call external systems from the entity.
5. Prevent external code from taking "shortcuts" via arbitrary setters.

State transition table:

| Current Status | Action | New Status | Condition |
|---|---|---|---|
| DRAFT | `addLine` | DRAFT | Valid SKU, positive quantity, valid unit price. |
| DRAFT | `place` | PLACED | At least one order line. |
| PLACED | `markPaid` | PAID | Payment transaction verified by service. |
| DRAFT | `cancel` | CANCELLED | Valid cancellation reason. |
| PLACED | `cancel` | CANCELLED | Business rules allow canceling before payment. |
| PAID | `markPaid` with same transaction reference | PAID | Can be treated as an idempotent repeat call. |
| PAID | `cancel` | **Invalid** | Requires separate refund workflow. |
| CANCELLED | `markPaid` | **Invalid** | Order already canceled. |
| PLACED / PAID / CANCELLED | `addLine` | **Invalid** | Order is no longer in DRAFT. |

This table shows **sample rules for the example system**, not rules enforced by JPA itself. Another domain may pick different transitions, yet must express them consistently.

## 6. Illustrative Entity: `PurchaseOrder` Enforcing Invariants

### 6.1. Defining Status

```java
package com.example.orders;

public enum OrderStatus {
    DRAFT,
    PLACED,
    PAID,
    CANCELLED
}
```

The enum expresses business status, stored by name with `@Enumerated(EnumType.STRING)` to avoid depending on enum declaration ordinal order.

### 6.2. `PurchaseOrder` Entity

```java
package com.example.orders;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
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

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "payment_reference", length = 100, unique = true)
    private String paymentReference;

    @Column(name = "cancel_reason", length = 300)
    private String cancelReason;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY,
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<PurchaseOrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
        // No-arg constructor for JPA.
    }

    public PurchaseOrder(Long customerId) {
        this.customerId = Objects.requireNonNull(
            customerId, "customerId"
        );
        this.status = OrderStatus.DRAFT;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public String getPaymentReference() {
        return paymentReference;
    }

    public List<PurchaseOrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(
            String sku,
            int quantity,
            BigDecimal unitPrice
    ) {
        requireStatus(OrderStatus.DRAFT, "add order line");
        lines.add(new PurchaseOrderLine(
                this, sku, quantity, unitPrice
        ));
    }

    public BigDecimal totalAmount() {
        return lines.stream()
                .map(PurchaseOrderLine::lineTotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public void place() {
        requireStatus(OrderStatus.DRAFT, "place order");

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Cannot place an order without order lines"
            );
        }

        status = OrderStatus.PLACED;
    }

    /**
     * Only call after the application service has verified
     * the payment transaction with a trusted source.
     *
     * @return true if this call transitioned status to PAID,
     *         false if the same paymentReference was already recorded.
     */
    public boolean markPaid(String reference) {
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid payment transaction reference"
            );
        }

        String normalized = reference.trim();

        // Webhook may be redelivered: do not duplicate effects.
        if (status == OrderStatus.PAID) {
            if (normalized.equals(paymentReference)) {
                return false;
            }
            throw new IllegalStateException(
                "Order was already paid by another transaction"
            );
        }

        requireStatus(OrderStatus.PLACED, "record payment");

        paymentReference = normalized;
        status = OrderStatus.PAID;
        return true;
    }

    public void cancel(String reason) {
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException(
                "Cancellation reason is required"
            );
        }

        if (status != OrderStatus.DRAFT
                && status != OrderStatus.PLACED) {
            throw new IllegalStateException(
                "Cannot cancel order in status " + status
            );
        }

        cancelReason = reason.trim();
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(
            OrderStatus expected,
            String action
    ) {
        if (status != expected) {
            throw new IllegalStateException(
                "Cannot " + action + " when order is in " + status
            );
        }
    }
}
```

Design analysis:

- **Constructor sets a valid initial state:** `DRAFT`.
- **No public `setStatus(...)`:** cannot switch to `PAID` merely because a controller assigned an enum.
- **`place()` checks invariants:** must be `DRAFT` and have lines.
- **`markPaid(...)` separates external payment verification:** entity only records a transaction already confirmed by the service.
- **`cancel(...)` enforces state preconditions:** cannot cancel a paid order directly.
- **`@Version`** helps the provider detect entity updates based on stale versions.
- **`@OneToMany`** models order lines whose lifecycle belongs to the order in the sample model.
- **`getLines()`** returns an unmodifiable view; edits are forced through domain methods.

`@Column(unique = true)` on `payment_reference` only expresses the unique constraint during schema generation; in a production database, migrations must enforce the actual constraint and clarify how `UNIQUE` treats `NULL`. It does not substitute for payment gateway idempotency rules if multiple callbacks/app instances run concurrently.

### 6.3. `PurchaseOrderLine` Entity

```java
package com.example.orders;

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
import java.util.Objects;

@Entity
@Table(name = "purchase_order_lines")
public class PurchaseOrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false, length = 80)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected PurchaseOrderLine() {
        // No-arg constructor for JPA.
    }

    PurchaseOrderLine(
            PurchaseOrder order,
            String sku,
            int quantity,
            BigDecimal unitPrice
    ) {
        this.order = Objects.requireNonNull(order, "order");

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than 0"
            );
        }
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Unit price cannot be negative"
            );
        }

        this.sku = sku.trim();
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public BigDecimal lineTotal() {
        return unitPrice.multiply(
            BigDecimal.valueOf(quantity)
        );
    }
}
```

`PurchaseOrderLine` is a separate JPA entity because it has `@Id`, yet its business lifecycle is coordinated by `PurchaseOrder`. Line creation is **package-private** to restrict external code from creating unattached lines outside the aggregate.

In this sample model:

- `PurchaseOrder.lines` is the inverse side of `@OneToMany(mappedBy = "order")`.
- `PurchaseOrderLine.order` is the owning side of the `order_id` FK.
- `addLine(...)` creates a new line with `order = this`, keeping both sides of the object graph consistent immediately upon addition.
- `cascade = ALL` and `orphanRemoval = true` are business decisions for this aggregate. Do not blindly copy that configuration to relationships between entities with independent lifecycles.
- `lineTotal()` is a pure calculation from the line's state; it does not query the DB or call repositories.

**Note:** `List` in this example does not declare `@OrderColumn` or `@OrderBy`. If **stable line order after reloading from the database** is required, design an explicit sequence number/ordering. Using `List` alone does not guarantee SQL ordering.

## 7. Business Methods Can Run on New Entities Without Auto-Persisting

A new entity can run through valid steps before ever calling JPA:

```java
PurchaseOrder order = new PurchaseOrder(123L);

order.addLine(
    "BOOK-001",
    2,
    new BigDecimal("120000.00")
);

order.addLine(
    "PEN-002",
    3,
    new BigDecimal("15000.00")
);

System.out.println(order.totalAmount()); // 285000.00
order.place();
```

At this point:

- `order` can still be **new/transient**.
- `order.getStatus() == PLACED`.
- No SQL has been emitted just because `place()` was called.
- Without calling `em.persist(order)`, the state still lives only inside the Java object.

This is a strength of domain methods: **they protect invariants even when the object is not attached to a persistence context**.

The service can then persist the new aggregate:

```java
em.persist(order);
```

If `@OneToMany(cascade = ALL)` is configured as in the example and the provider processes properly in a transaction, `PurchaseOrderLine`s will be persisted with their owner.

**Business actions do not strictly require running on a managed entity.** Distinguish "a method checks and updates an object per domain rules" from "state is durably synchronized to the database". Both are needed, yet belong to different responsibilities.

## 8. Business Methods on Managed Entities: Dirty Checking and Transactions

When working with an already-saved entity, the use case should load the entity into the **current unit of work's persistence context** and then call the domain action.

### 8.1. Placing an Existing Order

Java SE JPA example with a local transaction:

```java
public void placeOrder(
        EntityManagerFactory emf,
        Long orderId
) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        PurchaseOrder order = em.find(
            PurchaseOrder.class,
            orderId
        );

        if (order == null) {
            throw new IllegalArgumentException(
                "Order not found"
            );
        }

        order.place();

        // With a managed entity, no need for em.merge(order).
        // Dirty checking detects the status change.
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
```

Required imports include `jakarta.persistence.EntityManager`, `EntityManagerFactory`, `EntityTransaction`.

Flow:

```text
Service transaction
       |
       v
em.find(PurchaseOrder.class, id)
       |
       v
Managed PurchaseOrder
       |
       v
order.place()
  - status must be DRAFT
  - must have order lines
  - status -> PLACED
       |
       v
tx.commit() / flush
  - provider detects changes
  - checks version (@Version)
  - UPDATE and commit
```

The domain method **does not need to take an `EntityManager`**. It expresses business rules; the service supplies lifecycle/transaction boundaries.

### 8.2. Do Not Turn Services into Bags of Setter Calls

A service lacking domain encapsulation often writes:

```java
if (order.getStatus() == OrderStatus.DRAFT) {
    if (!order.getLines().isEmpty()) {
        order.setStatus(OrderStatus.PLACED);
    }
}
```

This style scatters rules across services, controllers, background jobs, and listeners, leading each place to interpret them differently. If orders can be placed from multiple entry points, one place might forget to check lines or status.

Replace with:

```java
order.place();
```

The service remains responsible for access control, transactions, queries, and integration; the entity centralizes invariants enforced for every caller.

## 9. Why Should Entities Not Call `persist()` or `merge()` Themselves?

A persistence-coupled design:

```java
// Avoid mixing database operations into domain entities:
public void place(EntityManager em) {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException();
    }
    status = OrderStatus.PLACED;
    em.merge(this);
}
```

Problems:

- The entity becomes tied to the JPA API and requires an `EntityManager` just to test actions.
- Domain methods cannot be used naturally on new entities in plain Java unit tests.
- `merge()` has semantics different from "save self", especially when `this` is detached.
- Business rules and transaction boundaries become tangled together.
- Easily produces fragmented transactions lacking atomicity when a use case modifies multiple entities.

Separation of responsibilities:

```java
// Inside entity:
public void place() {
    requireStatus(OrderStatus.DRAFT, "place order");
    if (lines.isEmpty()) {
        throw new IllegalStateException("Order is empty");
    }
    status = OrderStatus.PLACED;
}

// Inside application service:
public void placeOrder(Long id) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);
    // Check not found, authorization, concurrency...
    order.place();
}
```

A business method does not need to know whether the entity is managed to **protect business invariants**. Meanwhile, the application service needs to know it is operating on the right object so **changes are saved properly**.

## 10. Detached Entities: Do Not Edit Expecting Auto-Update to Database

Suppose a controller holds an entity from a previous request:

```java
PurchaseOrder orderFromOldRequest = ...;
// Old EntityManager is closed. Object is detached.

orderFromOldRequest.place();
```

In Java, `status` will change to `PLACED` if domain preconditions pass. Yet this change **is not automatically written to the DB by the current persistence context**.

The reliable approach in most REST systems:

1. Receive **ID, action, and required data** as a command/DTO.
2. Open a new transaction.
3. `find` the entity by ID in the new context.
4. Check permissions and client-supplied state version.
5. Call the domain method on the **active managed entity**.
6. Commit and return the result.

```java
public void placeFromCommand(Long orderId) {
    // Transaction is managed by the service.
    PurchaseOrder managed = em.find(
        PurchaseOrder.class,
        orderId
    );

    if (managed == null) {
        throw new IllegalArgumentException("Order not found");
    }

    managed.place();
}
```

### 10.1. `merge()` Is Not "Turn the Old Object into Managed"

JPA allows:

```java
PurchaseOrder managedCopy = em.merge(detachedOrder);
```

`merge()` **copies state** of the detached entity into an appropriate managed instance and returns that instance. The passed-in `detachedOrder` object itself **does not become managed**.

Common mistake:

```java
em.merge(detachedOrder);
detachedOrder.place(); // Operating on an object that is still detached.
```

In code that needs merge, use **the returned instance**. Yet in web use cases, **do not blindly merge an entire entity received from a client** because a stale snapshot can overwrite fields modified by others or fields the client lacks permission to edit.

### 10.2. Merge Does Not Resolve Business Conflicts

If a detached entity has `status = DRAFT` while the database already has `CANCELLED`, calling `merge()` does not automatically pick a domain-valid transition. Depending on version and provider, the operation may hit an optimistic locking conflict; merge cannot be treated as a "smart merge".

For a `placeOrder` command, read the fresh entity inside a transaction and call `place()`; if the database already holds `CANCELLED`, the domain method rejects it immediately based on current state.

## 11. A Managed Entity Can Still Hold Stale Data

Another false assumption:

> "If an entity is managed, its state is definitely the latest."

**Managed** only means the entity is managed by a context. In a long-lived context, the object may have been loaded before another transaction updated the row.

Example:

```text
Context A: load order #10 -> status DRAFT, version 3
Context B: load order #10 -> status DRAFT, version 3

Context B: cancel()
           commit -> status CANCELLED, version 4

Context A: still holds status DRAFT, version 3
           place() on stale state
```

The `place()` domain method only sees the state in **object A**, so it may permit transitioning from DRAFT to PLACED per local invariants. Yet in the database, the version has changed to CANCELLED.

That is why designs need both layers:

- **Entity methods** enforce the object's state transition rules.
- **Transactions + optimistic locking** verify the object was not changed by another transaction before writing.

If `PurchaseOrder` has `@Version`, when A flushes/commits using the stale version, the provider can detect the conflict and reject the update.

**You cannot rely solely on domain guard clauses to solve concurrent writes.** At method invocation time, in-memory state may already be stale; versions/locks are the concurrency control layer.

## 12. `@Version` and Optimistic Locking Protect State Transitions

### 12.1. Version Belongs to an Entity Record

In `PurchaseOrder`:

```java
@Version
@Column(name = "row_version", nullable = false)
private Long version;
```

The provider manages the version for optimistic locking. The application does not manually set or increment this field to bypass checks.

A timeline:

```text
Initially:
  order_id = 10
  order_status = DRAFT
  row_version = 3

Transaction A                     Transaction B
--------------------------        --------------------------
Loads DRAFT, version=3            Loads DRAFT, version=3
                                  cancel("Changed mind")
                                  UPDATE ... version 3 -> 4
                                  COMMIT
place()
UPDATE based on version=3
No longer matches DB version
=> OptimisticLockException / rollback
```

Provider SQL may look like:

```sql
UPDATE purchase_orders
SET order_status = 'PLACED',
    row_version = 4
WHERE id = 10 AND row_version = 3;
```

If no row matches because version changed, the provider detects a conflict. Exact SQL, when version increments, and detection depend on the provider; the key meaning is **preventing silent overwrites**.

### 12.2. Catch Conflicts at Transaction Boundaries

`OptimisticLockException` can occur at flush or commit, not necessarily right on the `order.place()` line.

```java
try {
    tx.begin();

    PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

    order.place();
    em.flush(); // May detect conflict here.

    tx.commit();
} catch (OptimisticLockException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }

    // Report conflict. Do not retry by silently overwriting.
    throw new IllegalStateException(
        "Order was modified by another user",
        ex
    );
}
```

In practice, frameworks may wrap optimistic locking failures into another exception at the transaction boundary. After a conflict, end the unit of work and use a **new context/transaction** if state needs reloading, rather than continuing the failed transaction.

### 12.3. Does `@Version` Cover All Changes Across an Object Graph?

Not automatically. A subtle point is that an **aggregate** spans multiple tables/collections:

```text
purchase_orders             purchase_order_lines
  id, status, version  <---- order_id, sku, quantity, price
```

If only a child entity `PurchaseOrderLine` is edited in transaction A, you cannot assume the **PurchaseOrder root** version always increments for every child edit across all providers/mappings. Whether parent version updates on collection changes depends on mapping/provider rules and the type of change.

If business rules require protecting **whole-aggregate** invariants—for example, one transaction placing an order while another adds a line—design appropriate **locking boundaries**:

- Perform aggregate operations inside short transactions.
- Consider locking the root entity with `OPTIMISTIC_FORCE_INCREMENT` for operations that only modify children yet must contend with parent status transitions.
- Use `PESSIMISTIC_WRITE` when high-contention operations must be serialized in short transactions.
- Give children their own versions if children can be updated independently.
- Verify constraints and business outcomes when the transaction can commit.

For example, an application service can explicitly force-increment the root version when a use case edits children yet must guard concurrent transitions:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId
);

em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

order.addLine(
    "BOOK-003",
    1,
    new BigDecimal("90000.00")
);
```

`OPTIMISTIC_FORCE_INCREMENT` must be used according to JPA and provider lock/version rules within an appropriate transaction. Not every use case needs force increment; it is a concurrency decision at the application layer, not something `addLine()` itself should call `em.lock(...)` for.

## 13. Long Web Forms: Actual State Lives in the Database, Not the Old Form

An order form might be opened at 09:00, and the user clicks "Place Order" at 09:15. Meanwhile, someone else canceled the order or edited its contents.

### 13.1. Expose Version in the DTO

When loading the screen, the service returns:

```json
{
  "orderId": 10,
  "status": "DRAFT",
  "version": 3,
  "totalAmount": "285000.00"
}
```

The client sends the action:

```json
{
  "orderId": 10,
  "expectedVersion": 3
}
```

`status` from the browser can assist UI display, yet must never be trusted as the source of truth for transitions. The service must look up the entity and rely on managed state inside the transaction.

### 13.2. Service Checks Client Version, Then Calls Domain Method

```java
public void placeOrder(
        EntityManagerFactory emf,
        Long orderId,
        Long expectedVersion
) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        PurchaseOrder order = em.find(
            PurchaseOrder.class,
            orderId
        );

        if (order == null) {
            throw new IllegalArgumentException(
                "Order not found"
            );
        }

        if (!Objects.equals(
                order.getVersion(),
                expectedVersion
        )) {
            throw new IllegalStateException(
                "Order changed since the user opened the form"
            );
        }

        order.place();

        // @Version still protects against race conditions occurring
        // after the manual check.
        em.flush();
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
```

Imports include `jakarta.persistence.*` and `java.util.Objects`.

**The two checks play different roles:**

1. Comparing `expectedVersion` against the freshly loaded version detects a **stale form** before editing.
2. Provider `@Version` checks for conflicts at write time, even if another transaction updated the row **right after the service read it**.

If an HTTP API uses ETag and `If-Match`, a precondition mismatch conflict can be reported with **412 Precondition Failed**. For application-level conflicts, **409 Conflict** is a common choice. Do not endlessly auto-retry and force an old payload, as that can mask lost updates.

### 13.3. Do Not Hold DB Transactions Open While the User Fills Out a Form

A proper flow is typically:

```text
GET /orders/10
  -> short read transaction
  -> DTO {id, status, version, lines}
  -> context/transaction ends

User edits or deliberates in browser
  -> no DB transaction held open

POST /orders/10/place
  -> short write transaction
  -> load fresh entity, check permissions/version
  -> order.place()
  -> flush/commit
  -> return result or conflict
```

An **extended persistence context** can be useful in tightly controlled stateful workflows, yet for REST/stateless services, returning DTO + version is usually simpler and safer.

## 14. Aggregate Design: Who Is Allowed to Modify Child Entities?

`PurchaseOrder` contains `PurchaseOrderLine`s. If another service has an independent repository for lines and edits them arbitrarily:

```java
PurchaseOrderLine line = em.find(
    PurchaseOrderLine.class,
    lineId
);

// A separate code path edits quantity/price bypassing PurchaseOrder.
```

it can bypass the rule "lines can only be edited while the order is DRAFT". If lines expose public setters, multiple entry points can break invariants even if `PurchaseOrder.place()` is written carefully.

### 14.1. Centralize Actions on the Aggregate Root

One organizational approach is having `PurchaseOrder` provide the API:

```java
order.addLine(sku, quantity, unitPrice);
order.place();
order.cancel(reason);
```

Changes to lines go through the root or a controlled domain service. When quantity edits are needed, add a method:

```java
public void changeLineQuantity(
        Long lineId,
        int newQuantity
) {
    requireStatus(OrderStatus.DRAFT, "edit quantity");

    PurchaseOrderLine line = lines.stream()
            .filter(it -> Objects.equals(it.getId(), lineId))
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException(
                "Order line not found"
            ));

    line.changeQuantity(newQuantity);
}
```

To apply this example, `PurchaseOrderLine` adds a **package-private** method:

```java
void changeQuantity(int newQuantity) {
    if (newQuantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be greater than 0"
        );
    }
    this.quantity = newQuantity;
}
```

This method illustrates the principle: **the root checks order status before allowing child edits**. If multiple alternative paths edit lines without going through the root, invariants will no longer be guaranteed.

### 14.2. Aggregate Boundaries Do Not Mean Always Fetching Everything

An aggregate root coordinating invariants does not mean every query must fetch all children in every use case. Services can use DTO projections when only lists/summaries are needed.

However, when a domain action must inspect all order lines—such as `place()` ensuring at least one line exists—the service must load or ensure the needed collection is accessible within an active persistence context.

**Lazy loading is about supplying the data a method needs**, not a reason to skip invariant checks.

## 15. Lazy Loading and Business Methods

In `PurchaseOrder`:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<PurchaseOrderLine> lines;
```

If `place()` calls:

```java
if (lines.isEmpty()) {
    throw new IllegalStateException("Order is empty");
}
```

and `lines` is an uninitialized lazy collection, the provider may need to query the database to check whether the collection has elements.

Inside a service transaction:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.place(); // Active context available to read lines.
```

Normally this works. Yet if `order` is detached and the collection was not loaded:

```java
em.close();
order.place(); // May fail when accessing lazy collection.
```

Depending on the provider, an error such as `LazyInitializationException` can occur. Do not react by:

- Blindly changing all collections to `EAGER`.
- Removing the `lines.isEmpty()` check.
- Opening a new entity manager inside the domain entity.
- Catching the lazy-loading exception and treating the order as valid.

The solution is having the **application service prepare enough state for the domain method to run**:

- Execute the command inside an appropriate transaction/persistence context.
- Use `JOIN FETCH` or entity graphs as needed.
- Explicitly define which state must be loaded for the action.
- Keep checks purely operating on already-loaded aggregate state.

### 15.1. Querying an Order and Needed Lines

```java
PurchaseOrder order = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    WHERE o.id = :id
    """,
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getResultStream()
.findFirst()
.orElseThrow(() -> new IllegalArgumentException(
    "Order not found"
));

order.place();
```

Use `LEFT JOIN FETCH` because a `DRAFT` order might not have any lines yet, and the domain method needs to throw the business error "order is empty" instead of the order vanishing from query results due to an `INNER JOIN`.

If an aggregate has multiple large collections, do not blindly fetch-join all of them as it can multiply SQL rows and consume excessive memory. Load only the exact state needed for the action.

## 16. Do Not Use Lifecycle Callbacks to Replace Business Methods

JPA provides callbacks such as:

- `@PrePersist`, `@PostPersist`.
- `@PreUpdate`, `@PostUpdate`.
- `@PreRemove`, `@PostRemove`.
- `@PostLoad`.

They are useful for behaviors tied to **persistence events**, yet **do not replace domain actions**.

### 16.1. Anti-Pattern: Placing an Order in `@PrePersist`

```java
@PrePersist
public void beforeInsert() {
    status = OrderStatus.PLACED;
}
```

This turns every newly persisted object into a placed order, even when the use case wants to save a draft. It mixes the business action "place" with the technical event "INSERT".

Another counterexample:

```java
@PreUpdate
public void onUpdate() {
    if (status == OrderStatus.DRAFT) {
        status = OrderStatus.PLACED;
    }
}
```

Any update—even editing a description or technical metadata—could trigger an unintended status transition. Furthermore, do not rely on callbacks for bulk JPQL UPDATEs or direct SQL, which do not invoke standard entity callbacks like managed entity updates.

### 16.2. Which Technical Tasks Suit Callbacks?

A typical example is an audit timestamp:

```java
@PrePersist
void onCreate() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
```

Or validating a simple local invariant at persistence time. However, if the invariant is "only a placed order can record payment", provide a `markPaid()` domain method with explicit guards instead of hiding transitions inside callbacks.

Callbacks have strict rules about permitted operations on the entity context. Do not put complex workflows inside callbacks that call repositories, send emails, make HTTP calls, or manage transactions.

### 16.3. Should Checks Exist in Both the Entity and the Database?

Combine layers:

- **Domain methods**: protect entity behavior/invariants before state changes.
- **Bean Validation** (when used): validate inputs, property constraints, or custom validation.
- **Database constraints**: enforce `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, `CHECK` when data can be written from multiple paths.
- **Optimistic/pessimistic locking**: protect against concurrent updates.

No single layer completely replaces the others.

## 17. Why `@Version` Matters Yet Is Still Insufficient for Some Invariants

Suppose there are two aggregates, `Account` and `PurchaseOrder`, and a rule: a customer cannot place orders exceeding their credit limit. `place()` can only inspect the order's own status and lines; the credit limit belongs to account/customer and can be modified by multiple transactions.

If you merely check:

```java
if (customer.getAvailableCredit().compareTo(order.totalAmount()) >= 0) {
    order.place();
}
```

two transactions can both see sufficient balance and place two orders exceeding the total credit limit—even when each order has its own `@Version`. This is a **multi-aggregate/multi-row invariant**, unsolved by per-order versioning alone.

Design the use case in an application/domain service with:

- A transaction boundary covering changes that must be atomic.
- Versioning/locking on the data used to decide credit availability.
- DB constraints where expressible.
- Credit reservation, ledger, or allocation mechanisms suited to the business.
- Conditional conflict/retry handling.

**An entity method should only promise conditions for which it holds sufficient data and ownership to enforce.** A method on `PurchaseOrder` should not sneakily run SQL to check credit limits without concurrency control.

## 18. Payment Workflow: State Transitions and External Side Effects

`markPaid(reference)` in the example only **records a verified payment**. It does not issue an HTTP request to a payment gateway.

A properly organized flow:

```text
Payment provider sends webhook
       |
       v
HTTP controller
  - verify signature, validate request
       |
       v
Application service
  - verify transaction/order ID, permissions, idempotency
  - open transaction
  - load managed PurchaseOrder
  - order.markPaid(reference)
  - save audit/outbox record if needed
  - commit
       |
       v
Process post-commit side effects via reliable mechanism
```

### 18.1. Do Not Send Emails Inside `markPaid()`

An entity method like:

```java
public void markPaid(String reference) {
    status = OrderStatus.PAID;
    emailClient.sendReceipt(...);
}
```

can send an email before the transaction commits. If commit fails due to optimistic locking or a DB error, the customer receives a "Payment succeeded" email even though the status was never saved.

Domain methods should change state and check invariants. If events must be published or emails sent, the application layer should coordinate with commit, such as via a **transactional outbox** or an appropriate reliable post-commit mechanism. Do not treat sending an email inside a transaction as atomic with the database.

### 18.2. Idempotency Is More Than Checking `status == PAID`

Webhooks are frequently redelivered multiple times. In the example:

```java
if (status == OrderStatus.PAID
        && normalized.equals(paymentReference)) {
    return false;
}
```

helps an entity already in `PAID` respond safely to the same payment reference. Yet for full idempotency in a multi-transaction environment:

- Identify the unique transaction reference at the payment gateway.
- Consider a unique constraint on `paymentReference` or a separate payment transactions table.
- Control concurrency with versions/locks.
- Separate external side effects from state updates; use an outbox when needed.
- Define behavior if the same transaction reference appears on **two different orders**.

The goal is keeping a business transition effectively **once-only**, not merely avoiding exceptions in one Java object.

## 19. Removed State Differs from Cancel / Soft Delete

A `CANCELLED` order often still needs to remain in the database for auditing, reconciliation, customer support, and reporting.

```java
order.cancel("Customer changed address");
```

is a **domain transition**:

```text
DRAFT/PLACED -> CANCELLED
Database row still exists
```

Whereas:

```java
em.remove(order);
```

is a **persistence removal** operation:

```text
managed entity -> removed
When synchronizing transaction, provider requests DELETE row
```

Do not use `em.remove` to "cancel an order" if business rules require keeping history. If the domain needs **soft delete**, define a dedicated attribute such as `deletedAt` or a disabled status, with matching query rules, unique constraints, and auditing.

An entity marked removed is still a Java object; calling a method that changes `status` on that object does not turn it into a normal update. The application service must explicitly decide whether a use case is **transitioning business state** or **deleting an entity**.

### 19.1. Do Not Force a Business State Solely Based on JPA Lifecycle

Do not deduce:

- `new` → must be DRAFT in every domain.
- `managed` → must be ACTIVE.
- `detached` → must be ARCHIVED.
- `removed` → must be CANCELLED.

Those are two completely separate axes. One domain may initialize a new entity directly in `PLACED`, or a saved entity may remain in `DRAFT` for weeks. Design follows business rules, not lifecycle terminology.

## 20. State Machines in Entities: Guard Clauses, Transition Tables, and Exceptions

With a small number of states, guard clauses in domain methods are usually clear enough:

```java
public void place() {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException(
            "Can only place orders in DRAFT status"
        );
    }
    if (lines.isEmpty()) {
        throw new IllegalStateException(
            "Order needs at least one line"
        );
    }
    status = OrderStatus.PLACED;
}
```

As the number of states grows, document a transition table:

| Action | DRAFT | PLACED | PAID | CANCELLED |
|---|---|---|---|---|
| Add line | Allowed | Blocked | Blocked | Blocked |
| Place | To PLACED | Blocked | Blocked | Blocked |
| Mark paid | Blocked | To PAID | Idempotent if same reference | Blocked |
| Cancel | To CANCELLED | To CANCELLED | Blocked / refund workflow | Blocked |

### 20.1. Exceptions Should Name the Right Error Kind

Distinguish:

- **Invalid input:** `IllegalArgumentException` or an appropriate validation exception.
- **Invalid transition:** `IllegalStateException` or a meaningful domain exception.
- **Entity not found:** application service returns an appropriate not-found error.
- **Insufficient permissions:** policy/service reports forbidden, rather than having the domain entity ask about the HTTP user.
- **Concurrency conflict:** handle `OptimisticLockException` / version mismatch at the transaction boundary.
- **Database constraint:** cause and response mapping must be handled in the persistence/application layer.

You can define a dedicated domain exception:

```java
public class InvalidOrderTransitionException
        extends RuntimeException {

    public InvalidOrderTransitionException(String message) {
        super(message);
    }
}
```

Domain exceptions classify errors more clearly, yet do not automatically turn exceptions into HTTP responses. The controller/application layer is responsible for mapping to the corresponding status/code/API contract.

### 20.2. Domain States May Differ from UI Labels

A UI may display `"Awaiting payment"` for `PLACED`, yet you should never let the UI pick a new enum and send `status = "PAID"` for the server to set directly.

APIs should express **commands**:

```text
POST /orders/{id}/place
POST /orders/{id}/cancel
POST /payment-webhooks
```

Commands make it much easier to attach exact permissions, version checks, auditing, and business transitions than a generic "PATCH status to arbitrary value" endpoint.

## 21. Interacting with Transaction-Scoped and Extended Persistence Contexts

### 21.1. Transaction-Scoped Context

A stateless use case typically:

```text
begin transaction
 -> load managed order
 -> check permissions
 -> call domain method
 -> flush/commit
 -> context ends; entity may detach
```

This is the simple, standard model for ordinary REST/service APIs.

### 21.2. Extended Persistence Context

With an **extended persistence context**, entities can stay managed across multiple transactions and conversational steps. That supports certain complex wizards yet introduces risks:

- Managed objects become stale relative to the database.
- A domain method checks stale in-memory state.
- Pending changes accumulate across multiple steps.
- Flush happens when the context joins a transaction at unexpected times.
- Holding many entities/collections consumes memory.

`@Version` helps detect many conflicts at commit, yet does not make reads in a long-lived context automatically fresh. When fresh state must be read from the DB, consider `em.refresh(managedEntity)` if discarding pending local changes is acceptable, or use a new transaction/context.

Never hold a DB transaction open across the minutes a user takes to fill out a form. For stateless applications, DTO + version and short transactions are usually simpler.

### 21.3. `EntityManager` Is Not Thread-Safe

Do not store an `EntityManager` in a singleton so all requests operate concurrently on managed entities. An `EntityManagerFactory` can be managed as shared, whereas an `EntityManager` needs appropriate scope/lifecycle.

Whether an entity is managed is information **tied to a specific context**, not "managed by the whole application".

## 22. JPA Operations Commonly Misused When Designing Domain Methods

| Operation | Technical Meaning | Should Not Be Misinterpreted As |
|---|---|---|
| `persist(entity)` | Requests putting a new entity under management and saving it. | "Confirming an order" in business terms. |
| `find(Class, id)` | Looks up entity by PK in context. | Always returning the freshest snapshot regardless of cache/isolation. |
| `merge(detached)` | Copies detached state into a managed instance, returns that managed instance. | Smart merging and automatic stale-data resolution. |
| `remove(entity)` | Marks entity for deletion from persistence store. | Changing business status to CANCELLED. |
| `flush()` | Synchronizes pending changes to DB inside transaction. | Committing or refreshing the entity. |
| `refresh(entity)` | Reloads state of managed entity from persistence store. | Guaranteeing conflict-free state or keeping all pending local changes. |
| `clear()` | Detaches all managed entities in context. | Deleting all DB records. |
| `detach(entity)` | Removes entity from context. | Changing entity to business state ARCHIVED. |
| `contains(entity)` | Checks whether entity belongs to that context. | Proving the row definitely exists in the DB. |
| `lock(entity, ...)` | Applies lock/version mechanism per lock mode. | Replacing business preconditions inside methods. |
| `@Version` | Protects optimistic locking on entity. | Automatically resolving merges or checking multi-table invariants. |

This table is especially helpful when a codebase has a repository method named `save()`. "Save" at the repository layer may encapsulate persist or merge logic; it **does not mean the domain action was valid**. Call the right business method beforehand prior to executing persistence operations.

## 23. Testing Business Methods Against Actual State

### 23.1. Pure Java Unit Tests for Business Transitions

Because entity methods do not depend on `EntityManager`, transitions can be tested without a database:

```java
@Test
void cannotPlaceEmptyOrder() {
    PurchaseOrder order = new PurchaseOrder(123L);

    assertThrows(
        IllegalStateException.class,
        order::place
    );
}

@Test
void placingDraftOrderWithLinesSucceeds() {
    PurchaseOrder order = new PurchaseOrder(123L);
    order.addLine(
        "BOOK-001", 2, new BigDecimal("120000.00")
    );

    order.place();

    assertEquals(OrderStatus.PLACED, order.getStatus());
}

@Test
void cannotAddLineAfterPlaced() {
    PurchaseOrder order = new PurchaseOrder(123L);
    order.addLine(
        "BOOK-001", 1, new BigDecimal("50000.00")
    );
    order.place();

    assertThrows(
        IllegalStateException.class,
        () -> order.addLine(
            "PEN-002", 1, new BigDecimal("10000.00")
        )
    );
}
```

Example uses JUnit 5: `org.junit.jupiter.api.Test`, `Assertions.assertThrows`, `Assertions.assertEquals`; plus `java.math.BigDecimal` imports.

These tests verify **business rules**. They do not verify JPA mappings or SQL.

### 23.2. Testing Idempotency of `markPaid`

```java
@Test
void samePaymentCallbackIsIdempotent() {
    PurchaseOrder order = new PurchaseOrder(123L);
    order.addLine(
        "BOOK-001", 1, new BigDecimal("50000.00")
    );
    order.place();

    assertTrue(order.markPaid("TXN-123"));
    assertFalse(order.markPaid("TXN-123"));

    assertEquals(OrderStatus.PAID, order.getStatus());

    assertThrows(
        IllegalStateException.class,
        () -> order.markPaid("TXN-DIFFERENT")
    );
}
```

This is a unit test for **one object**; it does not test contention across two transactions or database-wide uniqueness. Those cases require integration/concurrency tests.

### 23.3. Integration Test for Managed State and Dirty Checking

A combined JPA test:

1. Create a new order with lines, persist, and commit.
2. Open a new `EntityManager`, `find` the order by ID.
3. Call `order.place()` inside a transaction.
4. Commit and close the context.
5. Open another `EntityManager`, read back, and assert `status = PLACED`.

This test verifies: valid mapping, working managed lifecycle, and provider dirty checking saving changes.

### 23.4. Integration Test for Detached State

Another test:

1. Load order into `EntityManager A`.
2. Close A.
3. Call `order.place()` on the detached object.
4. Open `EntityManager B`, read the order from the DB.
5. Assert the database **has not changed** without an appropriate persistence operation.

This test prevents assuming "every object with an ID saves automatically".

### 23.5. Testing Optimistic Locking Conflicts

Use two independent entity managers:

```text
EM A: begin, find Order (version 5)
EM B: begin, find Order (version 5)

EM B: cancel() -> commit, version 6

EM A: place() -> flush/commit
      -> expect optimistic lock conflict
```

Transaction sequencing and isolation must suit the test database; tests should verify **no lost update occurs**, rather than depending on an exact SQL statement count.

If invariants span child collections, add tests with two transactions concurrently editing order lines and placing the order to verify the actual root-locking strategy.

## 24. Overall Blueprint for a Safe Use Case

A "place order" service can follow this diagram:

```text
             Request: PlaceOrder(orderId, expectedVersion)
                                |
                                v
                     Application service
                                |
                  +-------------+-------------+
                  |                           |
                  v                           v
           Authorization                Begin transaction
           who can place order?               |
                                              v
                                   Find managed PurchaseOrder
                                              |
                                              v
                                    Check existence/version
                                              |
                                              v
                                     order.place()
                                  - DRAFT?
                                  - Has order lines?
                                  - transition status to PLACED
                                              |
                                              v
                                     Flush / Commit
                                  - optimistic locking
                                  - database constraints
                                              |
                          +-------------------+-------------------+
                          |                                       |
                          v                                       v
                       Success                             Conflict/error
                          |                                       |
                          v                                       v
                  Return new-status DTO              Rollback and return proper error
```

The service does not replace domain methods; the entity does not replace the service. This separation enables:

- Unit testing domain rules without DB dependencies.
- Integration testing persistence lifecycles separately.
- Clear transaction and permission control per use case.
- Changing business transitions in one central place.
- Handling stale state/optimistic locking properly at commit boundaries.
- Having one place to handle retries, auditing, outbox, and external integration per policy.

## 25. Common Design Mistakes

| Issue | Cause | Remedy |
|---|---|---|
| Has `id != null` yet edits do not save | Entity is detached or ID is app-assigned, not managed. | Service loads managed entity inside transaction, or handles persist/merge per semantics. |
| `setStatus(PAID)` called before payment | Public setter without invariants. | Provide `markPaid(reference)` and call only after verification in service. |
| Controller calls `em.remove(order)` to "cancel order" | Confused persistence removed with business CANCELLED. | Call `order.cancel(reason)` if business needs history retained. |
| Placing an empty order succeeds | Business rule lived only in one controller; other entry points bypassed it. | Move check into `PurchaseOrder.place()`. |
| Calling `order.place()` on detached object yet DB unchanged | No context tracking the entity. | Open transaction, `find` managed order, apply command. |
| Using `merge()` and continuing to edit original object | `merge` returns another managed instance; original stays detached. | Use the result of `em.merge(...)` when merge is genuinely needed. |
| Merging old payload loses updates | Copying entire detached state without checking version/fields. | Read fresh entity, check version, apply intentional command. |
| Two transactions concurrently place/cancel order causing invalid state | Checked Java state only, lacked concurrency control. | Use `@Version` or locks at the proper aggregate boundary. |
| `@Version` on root yet child-only edits conflict undetected | Root version does not necessarily increment for every child edit. | Design locks/versions across invariant scope; consider `OPTIMISTIC_FORCE_INCREMENT`. |
| Domain method throws lazy-loading exception after request | Detached entity, unloaded collection. | Execute method in live context and fetch needed state. |
| `@PreUpdate` callback unexpectedly flips status | Put business transition inside persistence callback. | Use domain actions; reserve callbacks for appropriate technical logic. |
| Entity calls HTTP/payment gateway inside transaction | External side effects are not atomic with DB commit. | Service verifies first, updates state in transaction; outbox for side effects. |
| Canceling a PAID order just by flipping enum | Missing refund/reconciliation workflow. | Separate refund workflow with invariants and external coordination. |
| Client sends `status = PAID` and server trusts it blindly | Trusting unverified state from request. | API receives commands, authorizes, loads entity, calls domain method. |
| Treating `em.flush()` as final successful save | Flush is not commit. | Commit transaction and handle rollback/errors at boundary. |
| Calling `em.refresh(order)` indiscriminately to "avoid stale" | Can lose local pending changes. | Intentional freshness, version checks, and new contexts when needed. |
| Domain method accesses repository directly | Mixes persistence with invariants, hard to test and control transactions. | Domain keeps logic on its own state; service coordinates repositories. |
| Order updated via bulk SQL bypassing invariants | Bulk updates skip domain methods/callbacks unlike managed operations. | Limit bulk state transitions or enforce proper predicates/versions/constraints and auditing. |
| Sharing an EntityManager across threads | Context is not thread-safe and holds long-lived state. | Scope EM per unit of work/transaction; share EMF instead of EM. |

## 26. When to Use a Domain Method, Domain Service, or Application Service?

Not every rule belongs inside a single entity.

### 26.1. Domain Method on an Entity

Use when the rule depends primarily on **state owned by that entity/aggregate**:

- Only orders in `DRAFT` can add lines.
- Cannot place an order if the line list is empty.
- `PAID` orders cannot be canceled directly.
- Only record a verified payment reference.

These rules have enough data to evaluate inside the entity once the service prepares the required state.

### 26.2. Domain Service

Use when a decision has **domain business meaning** yet does not naturally belong to a single entity, for example:

- Calculating used credit across multiple accounts/orders.
- Inventory allocation policies across multiple warehouses.
- Multi-ledger reconciliation rules.

A domain service can take prepared objects/policies/results and return a decision; if it needs persistence access, define explicit interfaces/transaction boundaries rather than letting entities query the DB inside getters or callbacks.

### 26.3. Application Service

Use to orchestrate the use case:

- Receive commands from HTTP/messages.
- Authenticate and authorize.
- Open transactions.
- Find managed entities and fetch required data.
- Check versions/concurrency.
- Call domain methods/domain services.
- Persist data, integrate outbox/side effects, handle errors.
- Return DTO/API responses.

This boundary is especially important with JPA because domain methods **are not themselves responsible** for managed/detached status, flush, commit, and rollback.

## 27. Thinking Checklist When Writing a New Method

Before adding a method like `approve()`, `activate()`, `close()`, or `cancel()` to an entity, ask:

1. **What is the meaning of the action?** Does the method name express a business action or just a technical setter?
2. **Which current business states are allowed?** Is there an explicit state transition table?
3. **Which local invariants must be protected?** Does the entity hold enough state to check them?
4. **What is the outcome?** Mutate state, return an idempotent result, throw a domain exception, or emit a domain event?
5. **Does the object need to be managed?** Domain methods can run in pure Java; to save, the service must use an appropriate context/transaction.
6. **Are lazy associations required?** The use case must fetch data before the method uses it.
7. **Could client state be stale?** Is there an `expectedVersion`/ETag or suitable concurrency policy?
8. **Do multiple entities/rows participate in the invariant?** If so, how do root version/locks or transactions coordinate?
9. **Are there external side effects outside the database?** Emails, payments, and notifications must coordinate consistently with commit.
10. **What if the user submits the command twice?** Is the action idempotent, or should it return an explicit error?
11. **What if the transaction rolls back?** Are resources cleaned up and business states kept consistent?
12. **Do we need to delete the entity or just change state?** Distinguish `remove` from `cancel/disable/archive`.
13. **Is there any external path bypassing the method?** Can public setters, standalone line repositories, or bulk updates break invariants?
14. **Can the rule be unit-tested in plain Java?** If not, is the entity coupled too tightly to repositories/frameworks?

This checklist is not a mandatory JPA rule. It is a design tool to separate **domain state**, **persistence lifecycle**, and **concurrency**.

## 28. Self-Check Exercises

**1. Is an entity with `id = 100` definitely managed?**

No. It could be detached or have an application-assigned ID. `EntityManager.contains(entity)` tells whether the entity belongs to a specific context, though it does not classify all lifecycle states from false alone.

**2. Can an order in `DRAFT` already be saved in the DB?**

Yes. `DRAFT` is a business status; it does not mean the entity is new/transient.

**3. Why use `order.place()` instead of `order.setStatus(PLACED)`?**

`place()` is a business action that checks state/invariants before changing anything. A public setter allows code to bypass those preconditions.

**4. Does calling `place()` on a detached entity make JPA auto-write to the database?**

No. Detached objects are not tracked by the current context; the service must load a managed entity or run an appropriate persistence operation.

**5. Why is `em.merge(order)` not strictly required after `order.place()` on a managed entity?**

Because JPA dirty checking tracks changes on managed entities and synchronizes them at flush/commit within a valid transaction.

**6. Can `@Version` replace a `place()` method's guard clauses?**

No. `@Version` detects concurrent update conflicts; guard clauses protect business transitions. Both are needed under contention.

**7. What if a user opened a form at version 5 yet the DB is already at version 6?**

Report a conflict and let the user review fresh data rather than silently applying the stale payload. Optimistic locking still guards races at flush/commit.

**8. Is `em.remove(order)` equivalent to `order.cancel(reason)`?**

No. `remove` requests deleting the entity from the persistence store; `cancel` transitions business status and typically retains history.

**9. Is `@PreUpdate` appropriate for sending an "Order paid" email?**

No. Callbacks are persistence events that can fire before commit and are not safe places for external side effects.

**10. Why might `order.place()` throw a lazy-loading exception if called after the entity manager closes?**

Because it needs to read `lines`, yet the LAZY collection was not loaded and the entity is detached. The service must fetch needed state inside an active context.

**11. If two transactions simultaneously change a line and order status, is `@Version` on the root always enough?**

Cannot be assumed. Depending on mapping/provider, child updates may not increment root version. Protect whole-aggregate invariants with an appropriate lock/version strategy.

**12. How should a payment webhook delivered twice be handled?**

Design idempotency by transaction reference, ensure business effects are not duplicated, and enforce concurrency/uniqueness at the persistence layer.

**13. Should a SQL transaction stay open from when a user opens a page until clicking Save 20 minutes later?**

No. Use short transactions, return DTO + version, and re-verify state when processing the Save command.

**14. Does `merge()` turn the passed-in detached object into managed?**

No. `merge()` returns a managed instance; the original object remains detached.

**15. If rules involve inventory across multiple warehouses, should `PurchaseOrder.place()` query the database directly?**

Usually no. Let an application/domain service coordinate data sources and transactions/locking; entity methods hold invariants they own.

## 29. Summary

Designing business methods based on **actual entity state** requires distinguishing and coordinating **three layers**:

1. **JPA lifecycle state:** new, managed, detached, removed. This layer decides **whether the object is tracked and data synchronized**.
2. **Business state:** DRAFT, PLACED, PAID, CANCELLED... This layer decides **which actions are valid and which invariants must be protected**.
3. **Current reality and concurrency:** the database can be modified by other transactions. This layer requires **versioning/locking, transaction boundaries, and conflict handling**.

Responsibilities should be divided clearly:

```text
Controller / Consumer
        |
        v
Application service
  - Auth + authorization
  - Transaction + EntityManager
  - Load managed entity
  - Expected version / lock
        |
        v
Entity domain method
  - place()
  - cancel()
  - markPaid()
  - enforce invariants, transition business state
        |
        v
JPA provider
  - Dirty checking
  - @Version / optimistic locking
  - Flush / commit
        |
        v
Database
  - PK, FK, UNIQUE, CHECK
  - Committed data
```

Concise pattern to remember:

```java
// Entity: protects business meaning itself.
public void place() {
    if (status != OrderStatus.DRAFT || lines.isEmpty()) {
        throw new IllegalStateException(
            "Order does not meet conditions to be placed"
        );
    }
    status = OrderStatus.PLACED;
}

// Service: manages persistence state and transaction.
PurchaseOrder managed = em.find(
    PurchaseOrder.class,
    orderId
);
managed.place();
// Provider synchronizes changes at flush/commit,
// with optimistic locking if @Version is present.
```

**An entity in `DRAFT` is not necessarily transient; a managed entity is not necessarily the latest; a detached entity can still mutate in Java yet is not saved automatically.** Understanding these three points clearly helps design domain methods that are both expressive in business logic and safe across JPA and concurrent transactions.

### References

- [Jakarta Persistence — Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — `EntityManager`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitymanager)
- [Jakarta Persistence API — `@Version`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/version)
- [Jakarta Persistence API — `@OneToMany`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/onetomany)
