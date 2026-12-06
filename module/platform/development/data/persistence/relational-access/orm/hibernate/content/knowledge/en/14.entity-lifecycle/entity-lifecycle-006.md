# remove and the Conditions for Deleting an Entity in Hibernate ORM

## 1. Deleting an Entity Is More Than Calling One Method

In a sales application, suppose an administrator wants to delete a draft order:

~~~java
entityManager.remove(order);
~~~

This Java statement is short, yet its outcome depends on many conditions:

- Is **`order` currently managed** by the right persistence context?
- Does the operation happen within an appropriate **transaction**?
- Has Hibernate **flushed** to generate SQL DELETE, and has the transaction **committed**?
- Does the order have **OrderItems** belonging to its lifecycle; does the relationship have cascade/orphanRemoval?
- Do **Payment**, Shipment, or other tables hold foreign keys referencing the order?
- Is a paid order allowed to be physically deleted under **business rules**?
- Has another transaction just modified or deleted the order, causing an **optimistic locking conflict**?
- Does the caller have **permission** to delete this object?

Therefore, **remove and the conditions for deleting an entity** sit at the intersection of **entity lifecycle**, transactions, relationships, data integrity, and business rules.

In this lesson, we use Java 17+, Jakarta Persistence (JPA) with Hibernate ORM 6.x, Spring Boot 3.x, and PostgreSQL as examples. Most JPA principles apply to other providers; exact SQL, statement ordering, and certain Hibernate extensions may vary by version/dialect.

After this lesson, you will be able to:

1. Correctly identify **new/transient, managed, detached, and removed** states.
2. Know when **EntityManager.remove()** is valid and how to safely delete by ID.
3. Explain the difference between **marking removed**, **flush**, **commit**, and **rollback**.
4. Handle **cascade REMOVE**, **orphanRemoval**, foreign key constraints, and relationships to shared entities.
5. Avoid accidental deletions from **merging detached graphs**, bulk DELETE, or wrong cascade configurations.
6. Design deletions with business conditions, authorization checks, optimistic locking, and **soft delete** options when history retention is required.
7. Observe and test actual SQL.

## 2. Reviewing the Four Entity Lifecycle States

JPA manages entities according to conceptual states:

| State | Meaning | Example |
|---|---|---|
| **New / transient** | Newly created Java object, not yet managed by a persistence context | `new PurchaseOrder(...)` |
| **Managed / persistent** | Object currently tracked by a persistence context | Result from `entityManager.find(...)` inside a transaction |
| **Detached** | Previously managed object no longer attached to the current persistence context | Entity returned after `EntityManager` closes, or after detach/clear |
| **Removed** | Entity requested for deletion in the persistence context; SQL DELETE may not have executed yet | After calling `remove(managedOrder)` |

~~~mermaid
stateDiagram-v2
    [*] --> New: new Entity(...)
    New --> Managed: persist(entity)
    Managed --> Detached: detach / clear / close
    Detached --> Managed: merge(detached) returns managed copy
    Managed --> Removed: remove(managed)
    Removed --> [*]: flush DELETE + commit
    Managed --> [*]: end of management lifecycle
~~~

This diagram helps clarify main state transitions; **it is not a complete state machine of every JPA behavior**. For example, **merge** does not turn the original detached object into managed; it returns a managed instance containing the copied state. Calling remove on a new entity or an already-removed entity is handled differently from a detached entity.

### 2.1. The Most Important Condition: You Must Delete a Managed Entity

In JPA, **EntityManager.remove()** is designed to accept **a managed entity**. Example:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
if (order != null) {
    em.remove(order);
}
~~~

Within the same persistence context, **find()** returns a managed entity if the record exists. Hibernate knows what identity this entity has and can mark it for deletion.

Conversely:

~~~java
PurchaseOrder order = loadOrderInAnotherTransaction();

// order may already be detached.
em.remove(order); // Not a portable/valid way to delete a detached entity.
~~~

Under JPA, calling **remove()** on a detached entity is invalid and can throw **IllegalArgumentException**. A provider may detect this at call time or at an appropriate processing point; do not rely on provider-specific behavior to delete detached objects.

### 2.2. Case of a New Entity

~~~java
PurchaseOrder draft = new PurchaseOrder(...);
em.remove(draft);
~~~

For a new entity that has never been persisted, a direct remove operation **does not generate a SQL DELETE** for a non-existent record. JPA specifies that removing a new entity is generally ignored for that entity itself; still, be careful with cascades and relationships. Do not use this behavior as a trick to "cancel" an entire complex object graph without inspecting related entities.

If an entity was **persisted** and then **removed** before actual insertion, Hibernate can optimize and avoid writing the row to the DB; however, the outcome depends on flush timing, ID strategy, and cascades. Especially with IDENTITY, the INSERT might have already executed early to obtain the ID, followed by DELETE at flush.

### 2.3. Case of an Already-Removed Entity

When a managed entity is already in the removed state, calling remove again typically produces no useful additional deletion request. Still, do not build business logic around holding and continuing to use objects marked removed. Subsequent query, cascade, flush, and exception behaviors have specific state rules.

**Why distinguish them:** the Java object still remains in memory after remove, yet that proves neither that the SQL row is still present nor that it will remain after commit.

## 3. Transaction Conditions: remove, flush, and commit Are Three Different Moments

Visualize:

~~~mermaid
sequenceDiagram
    participant App as Application Service
    participant EM as EntityManager
    participant DB as Database
    App->>EM: find(PurchaseOrder, id)
    EM->>DB: SELECT (if needed)
    DB-->>EM: Data row
    EM-->>App: Managed PurchaseOrder
    App->>EM: remove(order)
    Note over EM: Mark REMOVED, process cascade
    App->>EM: flush() or reach flush point
    EM->>DB: DELETE ... WHERE id=?
    DB-->>EM: Statement completed / constraint error
    App->>DB: COMMIT
    DB-->>App: Transaction finished
~~~

In a normal transaction:

1. **find** loads the entity and attaches it to the persistence context.
2. **remove** requests entity deletion; Hibernate manages state transitions and cascades.
3. **flush** synchronizes changes to the DB via SQL.
4. **commit** ends the transaction; if successful, the deletion becomes committed and visible per other transactions' isolation levels.

**Calling remove does not mean DELETE has been sent immediately.** Hibernate may wait until flush, or perform other operations first to preserve FK integrity. Nor should you conclude a flushed DELETE is irreversible: if the transaction rolls back, uncommitted SQL changes are undone by the database.

Service example:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderDeletionService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public boolean deleteDraft(Long orderId) {
        PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
        if (order == null) {
            return false;
        }
        if (order.getStatus() != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be deleted");
        }
        em.remove(order);
        return true;
    }
}
~~~

This example assumes entity `PurchaseOrder` and enum `OrderStatus` defined below. **@Transactional** ensures both the status check and the delete operation occur in the same transaction. With Spring, errors at flush/commit may surface when the transactional method exits, even if **em.remove()** did not throw.

### 3.1. What If There Is No Transaction?

With a transaction-scoped persistence context, database-modifying operations require an active transaction. Missing a transaction can cause **TransactionRequiredException** or prevent work from being synchronized as expected depending on how the EntityManager is managed. In Spring Boot, do not call delete inside an ordinary non-transactional method and assume every configuration will commit.

~~~java
@Transactional
public void deleteById(Long id) {
    // Load, validate, and delete within the same transaction.
}
~~~

If a **@Transactional** method is called via **this.method()** inside the same object, Spring's default proxy-based transaction interception will not intercept self-invocation. Thus service structure and call sites also affect whether the annotation takes effect, not just its presence.

### 3.2. Rollback After remove

~~~java
@Transactional
public void deleteThenFail(Long orderId) {
    PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
    em.remove(order);
    em.flush();
    throw new IllegalStateException("Abort transaction for demonstration");
}
~~~

In standard Spring transaction setups, a runtime exception triggers rollback. The DELETE statement was sent at **flush**, yet was not committed; the row remains after a successful rollback. A callback or log executed before commit **must not be treated as proof of permanent deletion**.

## 4. Data Model: Orders, Line Items, and Products

We use the relationships:

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ PURCHASE_ORDERS : places
    PURCHASE_ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
    PURCHASE_ORDERS ||--o{ PAYMENTS : has
    CUSTOMERS {
        bigint id PK
        varchar email
    }
    PURCHASE_ORDERS {
        bigint id PK
        bigint customer_id FK
        varchar status
        bigint version
    }
    ORDER_ITEMS {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
    }
    PRODUCTS {
        bigint id PK
        varchar sku
    }
    PAYMENTS {
        bigint id PK
        bigint order_id FK
        varchar provider_ref
    }
~~~

Abbreviated PostgreSQL DDL:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE TABLE payments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    provider_ref VARCHAR(128) NOT NULL
);

CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_payments_order ON payments(order_id);
~~~

Two business rules:

1. **OrderItem** is a child whose lifecycle is bound to PurchaseOrder; deleting a draft order may delete its line items.
2. **Product** and **Customer** exist independently and are not deleted just because an order is gone. **Payment** is kept for reconciliation, so an order with payments must not be arbitrarily physically deleted.

Assume the DB has default foreign keys **without ON DELETE CASCADE**. If deleting a PurchaseOrder while OrderItems or Payments still reference it, the database can reject the DELETE due to FK constraints.

**Key point:** The ORM decides which entities are requested for deletion; the database enforces relationships and constraints. Having a Hibernate cascade does not mean the database ignores FKs, and having an FK does not mean Hibernate automatically guesses which children are allowed to be deleted.

## 5. Entity Mapping and Lifecycle Deletion Ownership

### 5.1. Independent Entities

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {}

    public Customer(String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid email");
        }
        this.email = email;
    }

    public Long getId() { return id; }
}
~~~

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    protected Product() {}

    public Product(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        this.sku = sku;
    }

    public Long getId() { return id; }
}
~~~

Do not place **CascadeType.REMOVE** from OrderItem to Product or from PurchaseOrder to Customer. An order does not own the lifecycle of customers or products.

### 5.2. PurchaseOrder Owns the Line Item Collection

~~~java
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

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer) {
        this.customer = Objects.requireNonNull(customer);
    }

    public void addItem(Product product, int quantity) {
        requireDraft();
        OrderItem item = new OrderItem(this, product, quantity);
        items.add(item);
    }

    public void removeItem(OrderItem item) {
        requireDraft();
        if (items.remove(item)) {
            item.detachOrder();
        }
    }

    public void confirm() {
        requireDraft();
        if (items.isEmpty()) {
            throw new IllegalStateException("Cannot confirm an empty order");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void cancel() {
        if (status == OrderStatus.CANCELLED) return;
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("Cannot cancel in current status");
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is no longer in draft status");
        }
    }

    public Long getId() { return id; }
    public OrderStatus getStatus() { return status; }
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

### 5.3. OrderItem Belongs to Order Lifecycle

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "order_items")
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

    protected OrderItem() {}

    OrderItem(PurchaseOrder order, Product product, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.order = Objects.requireNonNull(order);
        this.product = Objects.requireNonNull(product);
        this.quantity = quantity;
    }

    void detachOrder() {
        this.order = null;
    }

    public Long getId() { return id; }
}
~~~

These examples allow **OrderItem** to be deleted when removed from the collection via **orphanRemoval = true**. Calling `detachOrder` on the owning side keeps the in-memory object graph synchronized; because the child will be deleted via orphan removal, it does not remain with `order_id = NULL`. If the rule changes to transfer an OrderItem to another Order, redesign the helper/cascade/orphanRemoval configuration.

### 5.4. Payment Is Outside Arbitrary Physical Deletion

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "payments")
public class Payment {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "provider_ref", nullable = false)
    private String providerReference;

    protected Payment() {}
}
~~~

We **do not add CascadeType.REMOVE from PurchaseOrder to Payment**, because reconciliation history must be protected. If an order has a Payment referencing it, the database FK also helps prevent parent deletion. However, **FK is the final safeguard**, not a substitute for service-layer policy: the API should reject immediately with a clear business error rather than attempting DELETE and only surfacing an obscure database exception.

## 6. Deleting by ID: Load Managed Entity Then Validate

A service must handle:

- Non-existent ID;
- status that forbids deletion;
- unauthorized user;
- referencing Payments/Shipments;
- concurrent data changes by another transaction.

Spring Data JPA repository example:

~~~java
package com.example.shop.application;

import com.example.shop.domain.PurchaseOrder;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {}
~~~

~~~java
package com.example.shop.application;

import com.example.shop.domain.Payment;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PaymentRepository extends JpaRepository<Payment, Long> {
    boolean existsByOrder_Id(Long orderId);
}
~~~

Service using the repositories:

~~~java
package com.example.shop.application;

import com.example.shop.domain.OrderStatus;
import com.example.shop.domain.PurchaseOrder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final PurchaseOrderRepository orders;
    private final PaymentRepository payments;

    public OrderCommandService(PurchaseOrderRepository orders,
                               PaymentRepository payments) {
        this.orders = orders;
        this.payments = payments;
    }

    @Transactional
    public void deleteDraft(Long orderId) {
        PurchaseOrder order = orders.findById(orderId)
            .orElseThrow(() ->
                new IllegalArgumentException("Order does not exist"));

        // Real app: check caller's ownership/role here.
        if (order.getStatus() != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be deleted");
        }
        if (payments.existsByOrder_Id(orderId)) {
            throw new IllegalStateException("Order has payments and cannot be deleted");
        }

        orders.delete(order);
    }
}
~~~

**orders.findById(...)** returns a managed entity within a normal Spring Data JPA transaction; **orders.delete(order)** performs deletion through the repository/provider lifecycle as appropriate. With direct JPA you can call **em.remove(order)**. Exact behavior of repository methods depends on the Spring Data JPA version, yet the key pattern is **load → validate → delete on the managed entity inside the same use-case transaction**.

### 6.1. Why Service-Level Checks Alone Do Not Completely Prevent Race Conditions

~~~text
Transaction A: checks payments.exists... = false
Transaction B: creates Payment referencing Order and commits
Transaction A: DELETE Order
~~~

If both execute concurrently, a simple pre-DELETE check does not guarantee the condition still holds at commit time. The database FK will prevent deleting the parent once Payment exists, while business requirements may additionally call for:

- Locking or conditional updates on Order within the same transaction.
- All Payment creation flows following the same transaction/locking protocol.
- Optimistic locking with **@Version** when appropriate.
- Exception handling and conflict retry/warning policies.

Writing **if (exists...)** is readable validation, not proof of atomicity under concurrent requests.

### 6.2. Non-Existent ID: 404 or Idempotent Success?

Both API designs can make sense:

- **DELETE /orders/{id}** returns 404 if the order does not exist; suitable when clients need to know they supplied a wrong ID.
- **DELETE /orders/{id}** returns 204 if the order is already absent; suitable for an idempotent contract "ensure the resource no longer exists".

In HTTP, **idempotency** describes the effect of repeated calls, without requiring every call to return the exact same status code. Choose an explicit contract; do not use **remove(new OrderWithOnlyId(id))** as a shortcut to delete without loading.

## 7. Detached Entities: Why You Must Find a Managed Instance

A typical scenario:

~~~java
PurchaseOrder detached;

try (EntityManager first = emf.createEntityManager()) {
    detached = first.find(PurchaseOrder.class, 42L);
}

try (EntityManager second = emf.createEntityManager()) {
    second.getTransaction().begin();

    // Wrong: detached is not managed by second.
    second.remove(detached);

    second.getTransaction().commit();
}
~~~

This snippet illustrates a state error, **not code to run as-is**: an exception at remove can leave the transaction needing rollback and EntityManager cleanup. In real applications, always handle transaction cleanup on exceptions.

Replace with:

~~~java
@Transactional
public void deleteUsingEntityManager(Long id) {
    PurchaseOrder managed = em.find(PurchaseOrder.class, id);
    if (managed == null) {
        throw new IllegalArgumentException("Order not found");
    }
    if (managed.getStatus() != OrderStatus.DRAFT) {
        throw new IllegalStateException("This order cannot be deleted");
    }
    em.remove(managed);
}
~~~

### 7.1. Can You Merge Then Remove?

At the JPA API level, an operation such as:

~~~java
PurchaseOrder managed = em.merge(detached);
em.remove(managed);
~~~

can produce a managed copy before deletion. However, **this should not be treated as the preferred way to delete**, especially with detached objects sent from an API:

- Merge may copy incomplete state/associations.
- Cascade MERGE may load or synchronize many related entities.
- An object carrying only an ID does not prove the user is authorized to delete that entity.
- Detached data may be stale or modified by someone else.

It is better to **look up the latest entity by ID within the transaction, validate conditions, and then remove**. If you genuinely need merge semantics, clearly understand the graph, cascades, and return value; the original detached object does not become managed just from calling merge.

### 7.2. Can getReference Be Used to Delete Without SELECT?

~~~java
@Transactional
public void deleteKnownId(Long id) {
    PurchaseOrder reference = em.getReference(PurchaseOrder.class, id);
    em.remove(reference);
}
~~~

In some mappings/providers, **getReference** can return a proxy carrying the ID without first issuing a SELECT for the entire entity. However:

- `getReference` may not immediately verify whether the row exists; errors can surface on access or DELETE execution.
- Cascades, callbacks, optimistic versions, or business conditions may force Hibernate to load the entity or associations.
- You cannot verify DRAFT status, ownership, or existing Payments from a proxy carrying only an ID.
- Deletion is not guaranteed to always be a single SQL DELETE.

**Consider this approach only** when ID-based deletion is fully controlled and you explicitly handle non-existent/conflict cases. For orders with business rules, **find + validate + remove** is clearer and safer.

## 8. CascadeType.REMOVE: Deleting from Parent Down to Children

When PurchaseOrder has:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderItem> items = new ArrayList<>();
~~~

**CascadeType.ALL** includes **REMOVE**. When deleting a PurchaseOrder, Hibernate can propagate removal to appropriate OrderItems.

Illustrative SQL that may appear when deleting a draft order with two line items:

~~~sql
DELETE FROM order_items WHERE id = ?;
DELETE FROM order_items WHERE id = ?;
DELETE FROM purchase_orders WHERE id = ? AND version = ?;
~~~

This SQL example illustrates the principle of **deleting children before the parent to avoid violating FKs**. Hibernate has its own action queue, batching, dialect, and flush ordering; do not treat the literal ordering in the example as a contract for all configurations.

**Product still remains**: in the `OrderItem.product` mapping we did not declare cascade remove. Nor is there any reason to delete Customer when deleting an order.

### 8.1. What Cascade REMOVE Is and Is Not

| Action | With cascade REMOVE | Does Not Automatically Mean |
|---|---|---|
| `em.remove(parent)` | Propagates remove operation to cascaded related entities | Deletes every indirectly related entity across the entire database |
| Deleting child belonging to parent | May emit DELETE on child | Deletes the `Product` entity referenced by child if `Product` is not in that cascade |
| Deleting parent with many children | May emit multiple DELETEs depending on batching/mapping | Single SQL statement or database handles everything automatically |
| Calling remove before commit | Sets removed state, runs SQL at appropriate flush point | Data is permanently deleted immediately |

**CascadeType.REMOVE** generally makes semantic sense on **OneToOne / OneToMany** relationships with dependent lifecycles. Do not cascade remove on a **ManyToOne** pointing to shared Customer/Product. On **ManyToMany**, cascading remove to the other side can easily delete data shared by many owners and is rarely an appropriate portable choice.

### 8.2. What If Cascade Is Not Configured?

While OrderItems still reference PurchaseOrder, a parent DELETE may be rejected by the foreign key:

~~~sql
DELETE FROM purchase_orders WHERE id = 42;
-- May fail: order_items.order_id = 42 still exists
~~~

To delete a parent validly, you need an explicit policy:

1. ORM deletes children first via cascade or explicit remove calls; or
2. The database FK is designed with **ON DELETE CASCADE** and the application understands its effects; or
3. Reject deleting the parent while children exist if that is a business rule.

Not every FK should have ON DELETE CASCADE. For Payments and invoices requiring history retention, a foreign key blocking parent deletion can be the exact protection desired.

## 9. orphanRemoval: Removing an Element from a Collection Deletes the Child Entity

**orphanRemoval = true** on OneToMany or OneToOne expresses that a child no longer linked to its owner must be deleted according to the ORM lifecycle.

In the example:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
OrderItem item = ...; // Locate an item belonging to order.
order.removeItem(item);
~~~

After flush, Hibernate can generate:

~~~sql
DELETE FROM order_items WHERE id = ?;
~~~

Unlike:

~~~java
em.remove(order);
~~~

In the first case, **one OrderItem** is removed from the aggregate; in the second, **the entire PurchaseOrder** is requested for deletion and cascade can delete all children.

### 9.1. Distinguishing orphanRemoval from CascadeType.REMOVE

| Scenario | orphanRemoval | CascadeType.REMOVE |
|---|---|---|
| Removing one child from a still-existing parent's collection | Can delete the child | Configuring REMOVE alone does not auto-delete children when collection changes |
| Calling remove on parent | ORM applies owner/child removal rules per mapping | Propagates remove to cascaded children |
| Moving child to another parent | Do not do casually if child has dependent lifecycle and orphan removal | Must clarify lifecycle and owning side |
| Child exists independently | Usually unsuitable | Usually do not cascade remove from parent |

Do not transfer a child with orphanRemoval from parent A to parent B within the same transaction assuming the ORM will treat it purely as an FK update. A child that became an orphan may already be scheduled for deletion; re-attaching orphaned children is not a portable path to rely upon. If the domain allows changing owners, model the relationship and lifecycle accordingly, typically without using orphanRemoval this way.

### 9.2. Avoid Replacing the Managed Collection Instance

Avoid:

~~~java
public void replaceItems(List<OrderItem> incoming) {
    this.items = new ArrayList<>(incoming);
}
~~~

With Hibernate and orphanRemoval, replacing the provider-managed collection reference can raise an error like **collection with cascade="all-delete-orphan" was no longer referenced** or cause Hibernate to process bulk replacements. You should **keep the persistent collection** and only add/remove elements that genuinely changed, via helper methods updating both sides of the relationship.

Do not mechanically call **items.clear(); items.addAll(request.items())** when the client only wants to edit a quantity; that can delete and recreate all OrderItems, breaking identities and related data.

## 10. FK Constraints: The Database Has the Right to Reject DELETE

Even when an entity is managed and inside a transaction, **remove does not guarantee success**.

For example, order 42 has a Payment:

~~~sql
SELECT id, order_id, provider_ref
FROM payments
WHERE order_id = 42;
~~~

If a Payment still holds an FK to the order, executing:

~~~sql
DELETE FROM purchase_orders WHERE id = 42;
~~~

can trigger a constraint error. Hibernate typically wraps/converts JDBC exceptions into persistence exceptions; Spring may translate further into a form of **DataIntegrityViolationException** depending on the layer and handling point. Do not write logic depending on the exact exception message text of a specific database.

### 10.1. FK RESTRICT/NO ACTION, CASCADE, SET NULL

| FK Mechanism | When Deleting Parent | When to Consider |
|---|---|---|
| **RESTRICT / NO ACTION** | Blocks deletion if referencing children exist per DB/constraint semantics | Protecting history, payments, reconciliation |
| **ON DELETE CASCADE** | DB deletes matching child rows | Children truly belong to parent lifecycle and physical deletion is policy |
| **ON DELETE SET NULL** | DB clears reference to NULL | Children may exist independently, FK nullable |
| **ON DELETE SET DEFAULT** | DB sets default value if supported | Requirement exists and schema ensures valid default |

**Do not equate ON DELETE CASCADE with Hibernate CascadeType.REMOVE**:

- Hibernate cascade operates at the ORM layer and can trigger lifecycle callbacks/ORM statistics for deleted entities.
- Database cascade occurs inside the DB and may not fire JPA callbacks on individual deleted children.
- An entity already managed in the persistence context can retain stale state if the DB deletes rows purely via triggers/cascades outside direct tracking.
- Hibernate settings like **@OnDelete** can coordinate with FKs, yet require matching migrations/schemas; inspect SQL and evaluate cache/callback effects.

**Good design starts with data lifecycle**, not by picking CASCADE just to suppress exceptions.

## 11. Business Conditions: Not Every Entity Should Be Physically Deleted

Suppose order management rules are:

| Order Status | Physically Deletable? | Reason |
|---|---|---|
| **DRAFT**, no Payment/Shipment | Can be allowed | Draft data, no transaction history needs keeping |
| **CONFIRMED** | Usually not | Holds transaction value, inventory, audit, accounting records |
| **CANCELLED** | Policy-dependent, usually kept | Need to know why and when the order was cancelled |
| Already has Payment | Should forbid physical delete | Must reconcile and retain payment history |
| Under dispute/refund | No | Must preserve processing trail |

In order management applications, a UI request to "delete order" sometimes actually means **cancel order**, **hide from list**, or **archive**. Turning all of those into **DELETE** can destroy history.

### 11.1. Cancelling an Order Is a Business Action

~~~java
@Transactional
public void cancelOrder(Long orderId) {
    PurchaseOrder order = orders.findById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));

    // Check permissions, shipment status, payment, and refunds.
    order.cancel();
}
~~~

This action does not call remove. Dirty checking can emit:

~~~sql
UPDATE purchase_orders
SET status = 'CANCELLED', version = ?
WHERE id = ? AND version = ?;
~~~

Real business workflows may need to emit events, restock inventory, process refunds, or close shipment requests; those steps must be orchestrated in an appropriate transactional workflow rather than merely flipping an enum and considering it done.

### 11.2. Checking Deletion Authorization

Do not treat finding a row by ID as sufficient permission to delete it. A service in a multi-user system must verify:

- Is the caller authenticated and part of the owning tenant/unit?
- Does the order belong to this customer or an administrative role permitted to act?
- Does physical deletion require approval, limits, or audit logging?

Instead of loading an order by global ID across the whole system and checking loosely afterward, some systems choose queries like **findByIdAndTenantId** and enforce tenant scoping throughout the use case. Either way, missing authorization checks before DELETE is a security vulnerability, not merely a persistence issue.

## 12. Soft Delete vs. Hard Delete

**Hard delete**: the physical row is removed from the table. **Soft delete**: the row remains, marked hidden/deleted per policy, such as via **deleted_at**, **deleted**, or a business status.

| Criterion | Hard Delete | Soft Delete |
|---|---|---|
| Physical row | Deleted | Remains in DB |
| Referencing FKs | Can block/cascade | Usually still valid references |
| Default queries | Deleted rows not visible | Must consistently filter out hidden rows |
| Audit/history | Must be stored separately if needed | Can keep data in place; audit still recommended |
| Unique constraints | Keys can be reused depending on DB | Soft-deleted rows may still occupy keys |
| Retention & legal | Can satisfy actual deletion requirements | Does not replace personal data erasure when law/policy requires actual removal |
| Business impact | Hard to recover without backups | Can design a restore operation |

A schema:

~~~sql
ALTER TABLE purchase_orders
ADD COLUMN deleted_at TIMESTAMPTZ NULL;

CREATE INDEX idx_orders_active
ON purchase_orders(customer_id, id)
WHERE deleted_at IS NULL;
~~~

A business method can mark deletion:

~~~java
public void archive(Instant now) {
    if (deletedAt != null) return;
    deletedAt = java.util.Objects.requireNonNull(now);
}
~~~

In the entity, declare:

~~~java
@Column(name = "deleted_at")
private Instant deletedAt;
~~~

This illustrates a domain-controlled soft delete approach; you must add **deletedAt IS NULL** to default queries or apply a uniform filtering mechanism. Do not forget native queries, reports, joins, background jobs, and unique indexes.

### 12.1. Hibernate Support for Soft Delete

Starting in the Hibernate ORM 6.4 line, **@SoftDelete** is available for certain mapping styles, letting the ORM handle markers and filter deleted data within supported capabilities. Do not assume every Hibernate 6 version has this annotation or that it solves every retention/restore/audit rule automatically. Before choosing it, verify your exact version, mapping style, and schema migrations.

Custom **@SQLDelete** and filter/where-clause solutions also exist in legacy projects, yet often have edge cases with version parameters, bulk DML, associations, native queries, and row-count expectations. Do not copy a `@SQLDelete` annotation from another project without understanding provider version and parameter binding.

**Soft delete is not synonymous with cancelling an order.** A cancelled order may still be displayed as `CANCELLED` in reports, whereas soft delete typically means "hide record from standard queries". Define both concepts separately if the business needs both.

### 12.2. Unique Constraints with Soft Delete

If a customer has a UNIQUE email while soft-deleted rows remain in the table, that email can still be occupied under a standard unique constraint. In PostgreSQL, a partial unique index can restrict uniqueness to active rows:

~~~sql
CREATE UNIQUE INDEX uq_active_customers_email
ON customers(email)
WHERE deleted_at IS NULL;
~~~

This example assumes the `customers` table already has `deleted_at` and **no other UNIQUE constraint on email** conflicting with reuse. Modifying constraints in production must be handled carefully via planned migrations, not by adding an index and assuming the old constraint vanishes.

## 13. Version and Conflicts When Deleting

JPA uses **@Version** to support optimistic locking. With PurchaseOrder:

~~~java
@Version
private long version;
~~~

When deleting a versioned entity, Hibernate can generate:

~~~sql
DELETE FROM purchase_orders
WHERE id = ? AND version = ?;
~~~

If another transaction just executed UPDATE or DELETE changing the version/row, the affected row count may not match expectations; the provider can throw **OptimisticLockException** or an optimistic locking exception wrapped by Spring.

Race scenario:

~~~text
Transaction A: reads Order #42, status DRAFT, version 5
Transaction B: confirms Order #42, version becomes 6, commits
Transaction A: requests DELETE with id=42 and version=5
              -> Version no longer matches; Transaction A fails
~~~

This is why **checking status inside the same transaction** still requires a concurrency policy. If you omit @Version or use a bulk DELETE without checking version, you could delete a row whose state changed after it was read.

### 13.1. Should You Auto-Retry After an Optimistic Lock Conflict?

Do not retry just the DELETE assuming deletion is still allowed. You must **restart the use case/transaction**, reload fresh state, and re-verify permissions and business rules. If the order is now CONFIRMED, the right outcome may be rejecting deletion rather than retrying it.

### 13.2. Pessimistic Locking When Business Truly Requires It

In certain workflows, you may need to lock the row while checking and deleting:

~~~java
@Transactional
public void deleteDraftWithLock(Long id) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        id,
        jakarta.persistence.LockModeType.PESSIMISTIC_WRITE
    );
    if (order == null) return;
    if (order.getStatus() != OrderStatus.DRAFT) {
        throw new IllegalStateException("Order has transitioned status");
    }
    em.remove(order);
}
~~~

Row locking has cost, can cause waits or deadlocks, and protects fully only when related workflows follow the corresponding protocol. A lock on an order does not automatically block every Payment insertion from another client unless schema/isolation/logic coordinate. Choose locks based on contention and correctness needs rather than defaulting to `PESSIMISTIC_WRITE` for every DELETE.

## 14. JPQL Bulk DELETE Differs Fundamentally from EntityManager.remove()

JPA supports JPQL DELETE:

~~~java
int deletedRows = em.createQuery("""
        delete from PurchaseOrder o
        where o.status = :status
        """)
    .setParameter("status", OrderStatus.DRAFT)
    .executeUpdate();
~~~

This is **bulk DML**, not equivalent to running `EntityManager.remove()` on each PurchaseOrder.

| Property | EntityManager.remove(managed) | JPQL bulk DELETE |
|---|---|---|
| Unit of operation | Specific managed entity | Rows matching query condition |
| Entity lifecycle callbacks | Applied per entity removal mechanics | Does not invoke per-entity callbacks like remove |
| JPA entity cascades | Can be performed | Does not auto-perform per-entity cascade/orphan removal |
| Persistence context | Hibernate tracks removed state | Already-managed entities can become stale |
| @Version | Can participate in optimistic checking | Does not check per-entity version by default |
| SQL generated | May emit multiple SELECT/DELETE per graph | Usually set-based DML, though exact SQL depends on inheritance/DB |
| FKs | Must still be valid | Must still be valid; usually must handle children explicitly |
| Best suited for | Business use cases with rules/callbacks/cascades | Purpose-built batch cleanup |

**Major risk:** if PurchaseOrder has OrderItem FKs that are NOT NULL and bulk DELETE targets orders directly first, the DB can reject the deletion. Bulk JPQL **does not iterate through each order deleting children like cascade REMOVE**. For batch cleanup, design DELETE order, FK actions, or dedicated DB mechanisms intentionally.

### 14.1. Bulk DELETE and Stale Persistence Context

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, id);

em.createQuery("delete from PurchaseOrder o where o.id = :id")
    .setParameter("id", id)
    .executeUpdate();

// 'order' in the persistence context may still hold stale state.
~~~

After bulk DML, already-loaded managed entities may not know their SQL rows were deleted. Depending on the use case, you need to **flush pending changes before bulk**, then **clear** the persistence context or use a new EntityManager to avoid working with stale state. Clearing detaches current objects and can discard unflushed changes, so do not call it indiscriminately.

### 14.2. Staged Bulk DELETE

An administrative job deleting old draft orders might look like:

~~~sql
DELETE FROM order_items
WHERE order_id IN (
    SELECT id FROM purchase_orders
    WHERE status = 'DRAFT'
);

DELETE FROM purchase_orders
WHERE status = 'DRAFT';
~~~

This is only an illustrative SQL idea. In real systems, you must restrict by data age, tenant, absence of payments/shipments, locks, concurrency, batch sizes, and potentially handle other FKs. Two DELETE statements in a simple transaction can still race with another workflow adding a Payment or changing status; this alone does not make it a production-safe solution.

Systems with strict requirements may use **CTEs selecting and locking IDs**, batching by ID, handling FKs/constraints/transactions appropriately, and measuring DB impact. Do not deploy wide cleanup jobs directly from simplified examples without checking data retention policies.

### 14.3. Spring Data JPA: Delete Methods Are Not Identical

In Spring Data JPA, you may encounter:

~~~java
repository.delete(entity);
repository.deleteById(id);
repository.deleteAll(entities);
repository.deleteAllInBatch();
repository.deleteAllByIdInBatch(ids);
~~~

Entity-based methods can use lifecycle removal; **InBatch** methods typically use bulk deletes and **bypass per-entity JPA lifecycle callbacks/cascades**. Exact implementation, SELECT counts, and exception behavior when an ID does not exist depend on the Spring Data JPA version. Before replacing a delete loop with batch methods for optimization, verify whether business rules require cascades/orphan removal/validation.

## 15. Lifecycle Callbacks: @PreRemove and @PostRemove

JPA provides callbacks:

~~~java
import jakarta.persistence.*;

@Entity
public class AuditExample {
    @Id
    private Long id;

    @PreRemove
    void beforeRemoval() {
        // Hook before actual removal at the entity lifecycle level.
    }

    @PostRemove
    void afterRemoval() {
        // Hook after corresponding removal at the entity lifecycle level.
    }
}
~~~

With `EntityManager.remove()`, the provider can invoke entity lifecycle callbacks. **@PreRemove** runs before the actual deletion operation; **@PostRemove** runs after the corresponding ORM-level removal, with exact timing tied to flush. These callbacks **do not guarantee the transaction has committed**.

### 15.1. Do Not Send Emails or Delete Files Inside Callbacks

Suppose `@PostRemove` sends an "Order deleted" notification or deletes a file from object storage. If the DB transaction rolls back afterward, the notification/file may already be altered in external systems while the DB row still exists.

To coordinate post-commit side effects, use post-commit application events or a **transactional outbox** for high reliability. Callbacks should remain simple, avoiding repository calls, network calls, or logic that mutates the graph in ways not guaranteed by the provider.

### 15.2. Bulk DELETE Bypasses Entity Callbacks

~~~java
em.createQuery("delete from AuditExample a").executeUpdate();
~~~

This bulk command is not equivalent to loading each `AuditExample` and calling remove. If the system relies on `@PreRemove` to write audit records, bulk delete can bypass it. For data requiring audit trails, establish an independent audit mechanism compatible with direct DML, schedulers, and other database clients.

## 16. Deleting and Many-to-Many Relationships

Suppose Customer has a set of favorite products:

~~~java
@ManyToMany
@JoinTable(
    name = "customer_favorite_products",
    joinColumns = @JoinColumn(name = "customer_id"),
    inverseJoinColumns = @JoinColumn(name = "product_id")
)
private Set<Product> favoriteProducts = new HashSet<>();
~~~

When removing **one association**:

~~~java
customer.getFavoriteProducts().remove(product);
~~~

Hibernate can delete the **join-table row**:

~~~sql
DELETE FROM customer_favorite_products
WHERE customer_id = ? AND product_id = ?;
~~~

This **does not delete Product**. If deleting a Customer, its join-table links must be cleaned up via ORM or DB FK, while Products remain independent.

**Do not use CascadeType.ALL/REMOVE on ManyToMany just to remove an association**, because REMOVE can propagate to `Product` entities referenced by many Customers. If the link carries attributes such as favorited date or notes, consider a dedicated join entity to manage its lifecycle precisely.

## 17. Deleting in Entity Inheritance Hierarchies

Suppose `Payment` has subclasses `CardPayment` and `WalletPayment`. On `em.remove(cardPayment)`, Hibernate must delete data according to the **@Inheritance strategy**:

- **SINGLE_TABLE:** removes the row in a single shared table.
- **JOINED:** deletes data from subclass and root tables across the hierarchy, respecting FKs.
- **TABLE_PER_CLASS:** deletes the row from the corresponding concrete table.

Do not assume deleting one entity always equals a single statement. Table counts and inheritance strategies change the DML, even when the Java call is still `remove(entity)`.

In hierarchies with **@Version** on the root, optimistic locking must also be handled by the provider according to the strategy. Inspect actual SQL instead of writing a speculative native DELETE targeting only one table, especially with JOINED.

## 18. Bulk Deletion and Performance

For a few dozen draft orders, loading each entity and removing it may be acceptable to preserve callbacks/cascades. For millions of old rows, that approach risks:

- Loading too many entities/collections into the persistence context.
- Consuming heap and increasing garbage collection pressure.
- Triggering many SELECTs due to cascades/LAZY associations.
- Emitting many individual DELETEs, causing excessive round-trips.
- Holding transactions and locks for too long.

If batch entity removal is still necessary:

~~~java
@Transactional
public void deleteSmallManagedBatch(List<Long> ids) {
    for (Long id : ids) {
        PurchaseOrder order = em.find(PurchaseOrder.class, id);
        if (order != null && order.getStatus() == OrderStatus.DRAFT) {
            em.remove(order);
        }
    }
    em.flush();
    em.clear();
}
~~~

This illustrates **a small, already-authorized batch**, not an automatic solution for deleting millions of orders. After `clear`, all entities previously managed in the context become detached; do not keep modifying them expecting flushes.

For large cleanups, design **bounded batches** that can commit in chunks, pick clear criteria, and measure I/O, locks, WAL, and replication lag. Native/bulk SQL with explicit FK rules can be used when JPA callbacks are unneeded; include dedicated auditing, error tracking, and resumability.

### 18.1. JDBC Batching

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 30
        order_updates: true
~~~

JDBC batching can group compatible statements in certain scenarios, yet it does not change cascade semantics, remove constraints, or turn an N+1 SELECT use case into a single SELECT. DELETE batching capability depends on Hibernate version, ID/version mapping, driver, and batch settings; measure in practice. **hibernate.order_updates** aids UPDATE ordering in appropriate contexts; do not treat it as a specific setting for optimizing DELETE.

### 18.2. Why Deletion Ordering Matters

If a child table points to a parent table via a NOT NULL FK, the database typically requires deleting children before the parent unless the FK defines an appropriate action. With complex relationships:

~~~text
PurchaseOrder <- OrderItem
PurchaseOrder <- Payment
Payment       <- Refund
OrderItem     <- ShipmentLine
~~~

An "order deletion" cannot arbitrarily DELETE the parent first. Some children must also **retain history**, making physical parent deletion invalid. Designing deletion is an **aggregate lifecycle and retention policy** problem, not merely SQL ordering.

## 19. Monitoring SQL and Hibernate Statistics

Locally using Hibernate 6:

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

The **org.hibernate.SQL** logger tells you:

- Which tables have DELETEs generated?
- Are OrderItems deleted before PurchaseOrder?
- Is an FK updated to NULL instead of deleting the child?
- Is Hibernate issuing extra SELECTs to load associations for cascades/callbacks?

The bind logger **org.hibernate.orm.jdbc.bind** displays parameters (Hibernate ORM 6); it can expose IDs, customer data, or sensitive fields, so enable it only when appropriate and never leave TRACE on broadly in production.

Statistics:

~~~java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory = emf.unwrap(SessionFactory.class);
Statistics statistics = sessionFactory.getStatistics();

long beforeDeletes = statistics.getEntityDeleteCount();
long beforeStatements = statistics.getPrepareStatementCount();

// Execute remove and flush/commit in an isolated test.

long entitiesDeleted = statistics.getEntityDeleteCount() - beforeDeletes;
long statements = statistics.getPrepareStatementCount() - beforeStatements;
~~~

Assumes variable **emf** is an injected EntityManagerFactory. Counters are **SessionFactory-wide cumulative**, so before/after deltas can only be used in an isolated test without concurrent requests interfering. **EntityDeleteCount** does not equal rows deleted by DB cascades; **PrepareStatementCount** also does not reflect total round-trips or I/O.

When verifying results, after commit open a new transaction or persistence context and query the database. Do not rely solely on a removed entity still sitting in Java memory.

## 20. Testing remove Through JPA and the Database

Tests should prove **both the state inside the persistence context and the DB state after commit**.

### 20.1. Testing Managed State and Deletion SQL

An integration test skeleton:

~~~java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class RemoveLifecycleTest {
    @Autowired EntityManager em;

    @Test
    void removingManagedDraftDeletesOrderAndItsItems() {
        // Arrange: create Customer, Product, draft PurchaseOrder
        // with at least one OrderItem; persist in test transaction.

        // em.flush();
        // em.clear();
        // PurchaseOrder managed = em.find(PurchaseOrder.class, id);

        // Act:
        // em.remove(managed);
        // em.flush();
        // em.clear();

        // Assert: finding order by ID returns null; finding OrderItem
        // by ID also finds nothing; Product and Customer still exist.
    }
}
~~~

This is a skeleton describing the steps; appropriate fixtures, IDs, and domain/imports are required before running. With **@DataJpaTest**, test transactions typically roll back at test end, so proving an actual commit and observing from a new transaction requires appropriate test transaction configuration (such as TestTransaction or TransactionTemplate).

### 20.2. Testing Detached Entities

1. Create and persist a PurchaseOrder in transaction A.
2. Close EntityManager A or call **clear** so the object becomes detached.
3. In transaction B using another EntityManager, call `remove(detached)`.
4. Verify the appropriate state error and roll back B.
5. Reload the managed entity by ID, check business rules, then remove; verify results after commit.

The key insight is not only the exception, but that **Java object identity** differs from **persistence identity** (class + ID in context) managed by the ORM.

### 20.3. Testing FK Constraints

Create a PurchaseOrder and a referencing Payment; then attempt to delete the order without deleting the Payment. With FK constraints, the transaction must be rejected if the ORM still sends a parent DELETE. In the application, a good service should block earlier via policy and return a business error, yet the DB constraint must still remain in place.

Do not conclude FKs work properly just by checking in-memory collections: you must **flush or commit** so the database gets a chance to check constraints.

### 20.4. Testing orphanRemoval

1. Create an order with two OrderItems and commit.
2. In a new transaction, load the managed order.
3. Call helper **removeItem(item1)**, flush/commit.
4. Reload: only item1 is deleted; item2, Product, and Order remain.

This test is distinct from **em.remove(order)**; do not conflate the two behaviors into one combined test.

### 20.5. Testing Optimistic Conflicts

Open two independent transactions:

~~~text
T1: load Order, version = 3
T2: update Order, commit version = 4
T1: call remove on entity version 3, flush/commit
~~~

Expect T1 to fail to delete the record based on the stale version per optimistic locking. Verify the exception/row state in a real database (for example, PostgreSQL Testcontainers). Do not use the same persistence context for both flows because that does not simulate concurrency.

### 20.6. Testing Bulk DELETE vs. Entity Removal

Create data with lifecycle callbacks or child relationships; test:

~~~java
em.createQuery("delete from PurchaseOrder o where o.id = :id")
    .setParameter("id", id)
    .executeUpdate();
~~~

Observe whether callbacks/cascades differ from `EntityManager.remove`, whether FKs block the operation, and whether the persistence context still holds stale entities. Run tests only on self-created test data; never run a bulk DELETE without a WHERE clause on a real database.

## 21. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution Approach |
|---|---|---|
| `remove(entity)` throws `IllegalArgumentException` | Entity is detached or not a valid entity | Load managed entity via `find` in transaction then remove |
| Calling `remove` shows no immediate SQL DELETE | Hibernate defers until flush/commit | Observe at flush time, do not infer from Java call |
| DELETE appears in logs yet data remains | Transaction rolled back or query ran under different timing/isolation | Check commit, exceptions, and DB state from a new transaction |
| Parent DELETE fails with foreign key error | Children/Payments still reference parent | Define clear cascades, handle children, or forbid deletion |
| Deleting Order removes Product/Customer | Wrong cascade REMOVE/ALL to shared entities | Remove delete cascade from those relationships |
| Removing item from collection does not delete DB row | Missing orphanRemoval, modified wrong owning side, detached entity | Check mapping, helpers, and persistence context |
| Removing one child from List triggers orphan collection error | Replaced managed collection reference with a new list | Keep wrapper, modify via controlled add/remove |
| Deleting newly created record produces no DELETE | Entity was never inserted | Understand new state; no DB row to delete |
| Delete by ID fails because entity does not exist | `getReference` had not verified row, or race after query | Choose 404/204 contract and handle existence/concurrency explicitly |
| Bulk DELETE does not invoke `@PreRemove` | Bulk JPQL bypasses per-entity lifecycle | Use entity removal or dedicated auditing for bulk DML |
| Bulk DELETE leaves other objects holding stale data | Persistence context is not auto-synchronized with direct DML | Flush/clear or new EntityManager per use case |
| Deleting in a race condition loses newer data | Missing version check or business state check after concurrent update | `@Version`, locking, and retrying the full use case with revalidation |
| Soft delete configured yet queries still return deleted rows | Missing filter/deleted-flag predicate | Create consistent filtering policy; check native queries |
| Cannot recreate unique value that was soft-deleted | Old constraint still applies to hidden rows | Design partial unique index if domain allows |
| Batch/bulk delete lacks audit trail | Selected API bypasses callbacks | Use DB-level audit/outbox or explicit batch procedures |
| `Repository.deleteById` behaves unexpectedly on missing ID | API/version behavior and policy unaligned | Define explicit 404/204, test exact Spring Data version |

## 22. Comprehensive Practice: Properly Deleting a Draft Order

Build a small application with Customer, Product, PurchaseOrder, OrderItem, and Payment as in sections 4–5. Configure PostgreSQL and local SQL logging. Perform:

1. **Seed data:** one Customer, two Products, one DRAFT Order, and two OrderItems.
2. **Delete managed entity:** find Order in a transaction, remove, flush; observe DELETEs on `order_items` and `purchase_orders`.
3. **Verify independence:** after commit, open a new EntityManager and confirm Customer/Products still exist.
4. **Detached:** detach Order from context and call remove in another context; record the appropriate exception and fix with `find`.
5. **No transaction:** intentionally test a case in a test environment, observe `TransactionRequiredException`/configuration behavior; then add `@Transactional`.
6. **Rollback:** remove + flush then throw a runtime exception; verify the row survives after rollback.
7. **Orphan removal:** remove just one OrderItem; verify only that child is deleted.
8. **Payment FK:** create a Payment for an order; verify the service rejects deletion and the DB also enforces the foreign key.
9. **Confirmed:** transition status to CONFIRMED, call `deleteDraft`, and verify the business exception.
10. **Concurrency:** open two transactions; one confirms/changes version while the other attempts to delete; verify optimistic locking or fresh policy prevents data loss.
11. **Bulk DELETE:** compare entity remove with JPQL bulk, noting differences in callbacks, cascades, and persistence context state.
12. **Soft delete:** add `deleted_at` or use `CANCELLED` workflow; write a query selecting only active orders and test related unique constraints.

Record results in the table:

| Test Case | Initial Entity State | API Used | Observed SQL | Post-Commit Outcome |
|---|---|---|---|---|
| Delete DRAFT order | Managed | remove | Fill from log | Order/items gone |
| Delete detached object | Detached | remove | Fill from log | Rejected per JPA |
| Delete order with Payment | Managed | remove after policy check | Fill from log | Not deleted |
| Remove one OrderItem | Managed parent | removeItem | Fill from log | Only orphan deleted |
| Delete via JPQL bulk | Does not traverse managed entities | executeUpdate | Fill from log | Depends on FKs and predicates |
| Rollback after flush | Removed in transaction | remove + rollback | Fill from log | Row remains |

Do not fill in assumed SQL counts as observed run results. The goal is to **accurately observe behavior on your mapping and database**.

## 23. Design Checklist Before Implementing DELETE

Before any data-deletion use case, answer sequentially:

1. **What needs to be deleted?** Deleting an entity, removing an association, removing a collection value, or cancelling a transaction?
2. **Correct entity and access control?** How are ID, tenant, owner, role, and business rules checked?
3. **Is the object managed?** Use `find`/`getReference` appropriately; never remove detached objects.
4. **Does the transaction span validation and deletion?** Understand flush, commit, rollback, and commit-time exceptions.
5. **Are there lifecycle-dependent children?** Are `CascadeType.REMOVE`/`orphanRemoval` right; which Products/Customers must be kept?
6. **What do DB FKs permit?** RESTRICT/NO ACTION, CASCADE, SET NULL; do constraints truly exist in the DB?
7. **Are there history/audit requirements?** Choose soft delete, `CANCELLED` status, or hard delete appropriately.
8. **What if concurrent updates occur?** Are version/locks, conflict messages, and retry policies sound?
9. **Is bulk DML used?** Have skipped cascades/callbacks and stale persistence context handling been accounted for?
10. **Have you measured the SQL?** Verified exact deleted rows, statement counts, FKs, and DB state after commit?

## 24. Conclusion

In Hibernate, **remove** is a request to transition a **managed entity** to the removed state inside the persistence context. SQL DELETE is generated on synchronization (flush) according to mapping and transaction rules, while durable effectiveness of the change depends on **commit**. Conditions for successful deletion go beyond "finding the object": they must align with cascade/orphanRemoval relationships, database foreign keys, optimistic locking, and business rules.

In an order system, **OrderItems may be deleted when a draft Order is deleted**, while **Products and Customers must not be deleted along with it**. An existing Payment can require rejecting physical deletion; for confirmed orders, **cancellation/soft delete** usually models business intent better than hard delete. When batch processing is required, remember that bulk DELETE does not go through individual entity lifecycles like `EntityManager.remove`.

By explicitly designing **who owns data lifecycles, when deletion is permitted, what happens to related entities, and how to prove post-commit results**, remove operations become far safer and easier to maintain than merely invoking an ORM method.
