# Applying REMOVE According to Data Ownership Boundaries in JPA

In **Jakarta Persistence (JPA)**, `EntityManager.remove()` deletes an entity from the database according to entity lifecycle rules. When an entity has relationships with other entities, you can also request **propagation of the delete operation** using `CascadeType.REMOVE` or `CascadeType.ALL`.

However, an entity **having a reference** to another entity does not mean it **owns the lifecycle** of that entity. An order has its own order lines belonging to it, while also referencing a customer and multiple products. Deleting a draft order may reasonably delete its accompanying lines, yet must never delete the customer or shared catalog products.

This is the lesson's guiding principle:

> **Propagate REMOVE only when the source entity genuinely has the authority to end the target entity's lifecycle.** That authority must come from data ownership boundaries and business rules, not merely because Java has a reference field or SQL has a foreign key.

Example of intentional configuration:

```java
// A PurchaseOrder genuinely owns the lifecycle of its OrderLines.
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines = new ArrayList<>();

// PurchaseOrder only REFERENCES Customer; it does not own Customer.
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

The first configuration allows deleting order lines together with the order when domain-appropriate. The second **does not** delete the customer when an order is deleted. This article explains how to determine ownership boundaries, write accurate mappings, handle `orphanRemoval`, foreign keys, database cascades, transactions, performance, historical data, and dangerous scenarios.

## 1. What is a data ownership boundary?

In a business model, an entity can:

- **Own the lifecycle of another entity:** if the parent entity no longer exists, the child entity loses meaning or is not allowed to exist independently.
- **Merely hold a link to an independent entity:** the linked entity has its own identity and lifecycle and can be referenced from many places.
- **Have a business relationship requiring history retention:** even if an object was created in another object's workflow, legal or audit rules may require the data to persist.

E-commerce system example:

```text
                        Customer#10
                            ^
                            | reference, DO NOT cascade delete
                            |
                      PurchaseOrder#100
                            |
              +-------------+------------------+
              |                                |
       OWNS lifecycle                   Other relationship
              |                                |
        +-----+------+                  PaymentRecord#501
        |            |                 (transaction history)
    OrderLine#1  OrderLine#2             do not auto-delete
        |            |
        v            v
     Product#8     Product#9
       (shared, DO NOT cascade delete)
```

When deleting a **draft order**:

1. `OrderLine#1` and `OrderLine#2` can be deleted along with it if they genuinely belong exclusively to that order.
2. `Customer#10` continues to exist.
3. `Product#8` and `Product#9` continue to exist because many other orders may reference them.
4. If `PaymentRecord#501` already exists, business rules may **forbid physically deleting the order**. Depending on retention needs, the order status may be cancelled or archived instead of deleted.

**Ownership boundaries do not necessarily coincide with `@OneToMany` relationships.** A user may have many posts, yet deleting a user account is not necessarily allowed to delete all published posts. That rule depends on the domain, not a single JPA annotation.

### 1.1. Aggregates and dependent lifecycles

In Domain-Driven Design, an *aggregate* typically has an *aggregate root* responsible for enforcing business invariants. Child entities within the aggregate can have their own IDs, while operations creating/modifying/deleting them are coordinated through the root.

Example `Cart` and `CartLine`:

```text
Cart (aggregate root)
    |
    +-- CartLine (exclusively belongs to cart)
    +-- CartLine (exclusively belongs to cart)
```

Deleting a cart can delete all cart lines. However, `CartLine.product` pointing to `Product` in the catalog is a **cross-aggregate reference**: catalog products must live independently.

Aggregate thinking helps design cascades, though you do not have to turn every JPA relationship into an aggregate. Ask **who is allowed to delete whom**, not just **who holds which collection**.

### 1.2. Data ownership differs from JPA's owning side

Two concepts use the word "owning" with different meanings:

| Concept | Question it answers |
| --- | --- |
| **Domain lifecycle ownership** | When deleting A, is it allowed or required to delete B? |
| **JPA mapping owning side** | Which side of the association is responsible for mapping the foreign key or join table? |

In a bidirectional relationship:

```java
// On parent:
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

// On child:
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

`OrderLine.order` is the **JPA owning side** because it manages `order_id`. However, in terms of **business lifecycle**, `PurchaseOrder` may own `OrderLine` and have authority to delete children. There is no contradiction: each concept applies at a different layer.

**Never place cascade REMOVE from child to parent merely because `@ManyToOne` is the owning side.**

## 2. How does CascadeType.REMOVE work?

When calling:

```java
entityManager.remove(parent);
```

JPA transitions a **managed parent entity** to the `removed` state. If the association from parent to children declares `cascade = CascadeType.REMOVE`, the remove operation propagates to the eligible target entities.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines = new ArrayList<>();
```

Logically:

```text
entityManager.remove(order)
             |
             +-- remove(OrderLine#1)
             |
             +-- remove(OrderLine#2)
             |
             +-- remove(PurchaseOrder#100)
```

The order illustrates lifecycle semantics, **not a guarantee that the provider invokes Java methods or emits SQL in this exact diagram order**. The provider synchronizes changes compatibly with the transaction, foreign keys, and mapping.

### 2.1. REMOVE is operation propagation, not automatic data loading

`CascadeType.REMOVE` only specifies which lifecycle operation propagates. It is not equivalent to:

- `FetchType.EAGER`: eagerly loading the association.
- `orphanRemoval = true`: handling children detached from the relationship.
- `ON DELETE CASCADE`: database-level deletion rule.
- `@JoinColumn`: foreign key configuration.
- `@Version`: optimistic locking mechanism.

A `LAZY` collection can still cascade REMOVE. The provider may need to query to find the children to delete; **LAZY does not block cascaded deletion**.

### 2.2. Is cascade REMOVE enabled by default?

No. On relationship annotations, when `cascade` is omitted, the default is **no JPA cascade**.

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

This snippet does not instruct `remove(order)` to propagate to each OrderLine.

If the child has a `NOT NULL` foreign key to the order, deleting the order may be rejected by the database due to FK constraints unless an appropriate child-handling policy exists.

### 2.3. What does CascadeType.ALL include?

`CascadeType.ALL` includes the standard JPA operations:

- `PERSIST`
- `MERGE`
- `REMOVE`
- `REFRESH`
- `DETACH`

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

This configuration is **not merely a convenience for persist**: it also allows remove, refresh, and detach to propagate. If you only need to create and update children, use:

```java
cascade = {CascadeType.PERSIST, CascadeType.MERGE}
```

instead of enabling `ALL` out of habit. Adding `REMOVE` is a **separate business decision**, not an automatic consequence of entities being related.

## 3. Portable REMOVE scope in JPA

Under standard Jakarta Persistence rules, `cascade = REMOVE` is intended for associations such as **`@OneToOne` and `@OneToMany`**. Applying cascade REMOVE across shared associations like `@ManyToMany` or the `@ManyToOne` direction should not be relied upon as safe portable behavior; providers may handle it in specific ways, yet **the deletion semantics can be domain-wrong even when the code runs**.

Guiding table:

| Relationship | Can cascade REMOVE make sense? | Business condition |
| --- | --- | --- |
| `@OneToOne` | Yes | Target entity is a private dependent object, unshared and without independent retention duty. |
| `@OneToMany` | Yes | Children belong to parent's lifecycle, cannot move to another owner, and may be deleted with parent. |
| `@ManyToOne` | Usually no | Target parent is typically referenced by many entities; deleting one child must not delete parent. |
| `@ManyToMany` | Avoid cascade REMOVE | Both sides are usually independent; deleting the link does not mean deleting the shared entity. |

**Do not treat this table as a rule based solely on multiplicity.** There are `@OneToMany` relationships where child entities remain independent in ownership, retention law, or audit. Conversely, a `@OneToOne` can simply link two independent entities. Evaluate lifecycle policy before enabling cascade.

## 4. Consistent example: PurchaseOrder and OrderLine

Suppose a system has these entities:

- `Customer`: customer existing independently, having many orders.
- `Product`: catalog product, referenced by many order lines.
- `PurchaseOrder`: order placed by a customer.
- `OrderLine`: detail line of an order, storing a snapshot of quantity/price at order time.

Assume business rules allow **physically deleting a DRAFT order that has no payments yet**, along with deleting its order lines. Once an order is paid/invoiced, the system follows a different history retention policy.

### 4.1. Illustrative SQL schema

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_state VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(15, 2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT fk_lines_product
        FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE payment_records (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    provider_reference VARCHAR(100) NOT NULL,
    CONSTRAINT fk_payments_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

In this schema:

- `order_lines.order_id` is an FK to the orders table.
- `order_lines.product_id` is an FK to product; deleting OrderLine **does not delete Product**.
- `purchase_orders.customer_id` is an FK to customer; deleting Order **does not delete Customer**.
- `payment_records.order_id` is an FK holding payment history. If a record exists, the FK can block deleting the order; that may be desirable.

Which table *holds the foreign key* **does not determine cascade REMOVE direction**. Even though `OrderLine` holds the FK to `Product`, it must not delete the product.

### 4.2. Customer and Product entities

These two entities have independent lifecycles:

```java
package com.example.shop;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected Customer() {}

    public Customer(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() { return id; }
}
```

```java
package com.example.shop;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String sku;

    protected Product() {}

    public Product(String sku) {
        this.sku = sku;
    }

    public Long getId() { return id; }
}
```

These entities are created by separate customer/catalog management workflows. Orders merely **reference** them. Therefore, neither `PurchaseOrder` nor `OrderLine` declares `CascadeType.REMOVE` on associations to `Customer` or `Product`.

### 4.3. PurchaseOrder entity

```java
package com.example.shop;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    public enum State { DRAFT, CONFIRMED, CANCELLED }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_state", nullable = false, length = 20)
    private State state = State.DRAFT;

    @Version
    @Column(nullable = false)
    private Long version;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY,
        cascade = {
            CascadeType.PERSIST,
            CascadeType.MERGE,
            CascadeType.REMOVE
        }
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer) {
        this.customer = Objects.requireNonNull(customer);
    }

    public void addLine(
            Product product,
            int quantity,
            BigDecimal unitPrice) {
        if (state != State.DRAFT) {
            throw new IllegalStateException("Order is not a draft");
        }
        OrderLine line = new OrderLine(product, quantity, unitPrice);
        line.assignOrder(this);
        lines.add(line);
    }

    public Long getId() { return id; }
    public State getState() { return state; }
    public List<OrderLine> getLines() { return lines; }

    public void confirm() {
        if (state != State.DRAFT) {
            throw new IllegalStateException("Only drafts can be confirmed");
        }
        state = State.CONFIRMED;
    }
}
```

Here:

- `@ManyToOne customer` **has no cascade**: the order does not own the customer's lifecycle.
- `@OneToMany lines` has `CascadeType.REMOVE` because the example assumes order lines belong exclusively to the order.
- `PERSIST` and `MERGE` are additionally declared because business rules also want to create/update lines via the order.
- **Do not use `CascadeType.ALL`** just because those three operations are wanted; listing them explicitly makes the policy clear.
- This example **does not enable `orphanRemoval`** in order to separate deleting the whole order from removing a single line in subsequent sections.

### 4.4. OrderLine entity

```java
package com.example.shop;

import java.math.BigDecimal;
import java.util.Objects;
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

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(nullable = false)
    private int quantity;

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected OrderLine() {}

    OrderLine(Product product, int quantity, BigDecimal unitPrice) {
        this.product = Objects.requireNonNull(product);
        this.unitPrice = Objects.requireNonNull(unitPrice);

        if (quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.quantity = quantity;
    }

    void assignOrder(PurchaseOrder order) {
        this.order = order;
    }

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public PurchaseOrder getOrder() { return order; }
}
```

`OrderLine.order` is the association's owning side and controls the `order_id` foreign key. Yet **cascade REMOVE from PurchaseOrder to OrderLine** is declared on the parent `@OneToMany` side. These two directions are completely valid and serve different purposes.

Specifically:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
private Product product;
```

does not have `cascade = REMOVE`. Adding cascade REMOVE here would mean deleting an order line could propagate deletion to a catalog product used by many other orders—a severe business bug.

## 5. Draft order deletion flow in a transaction

With existing entities, a Java SE service using `EntityManager` can do:

```java
package com.example.shop;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class DraftOrderDeletionService {
    private final EntityManagerFactory factory;

    public DraftOrderDeletionService(EntityManagerFactory factory) {
        this.factory = factory;
    }

    public boolean deleteDraft(long orderId) {
        EntityManager em = factory.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                PurchaseOrder order =
                    em.find(PurchaseOrder.class, orderId);

                if (order == null) {
                    tx.commit();
                    return false;
                }

                if (order.getState() != PurchaseOrder.State.DRAFT) {
                    throw new IllegalStateException(
                        "Only draft orders can be deleted"
                    );
                }

                Long paymentCount = em.createQuery(
                        "SELECT COUNT(p) FROM PaymentRecord p " +
                        "WHERE p.order.id = :orderId",
                        Long.class
                    )
                    .setParameter("orderId", orderId)
                    .getSingleResult();

                if (paymentCount > 0) {
                    throw new IllegalStateException(
                        "Order has payment history"
                    );
                }

                em.remove(order); // Cascade REMOVE to OrderLine.

                tx.commit();
                return true;
            } catch (RuntimeException error) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw error;
            }
        } finally {
            em.close();
        }
    }
}
```

In this snippet, `PaymentRecord` is an entity stored in the `payment_records` table; a minimal mapping for it:

```java
package com.example.shop;

import jakarta.persistence.*;

@Entity
@Table(name = "payment_records")
public class PaymentRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "provider_reference", nullable = false)
    private String providerReference;

    protected PaymentRecord() {}
}
```

The illustrative classes use the same package and a persistence unit containing all entities. The example assumes a resource-local transaction is configured; with Spring/JTA, transaction boundaries differ.

### 5.1. Business steps

```text
BEGIN TRANSACTION
        |
        +-- find(PurchaseOrder, id)
        |         |
        |         +-- null -> result "does not exist"
        |
        +-- Check DRAFT status
        |
        +-- Check no payment history exists
        |
        +-- remove(order)
        |         |
        |         +-- cascade REMOVE to OrderLines belonging to order
        |
        +-- FLUSH / COMMIT
                  |
                  +-- DB executes DELETEs respecting constraints
                  +-- Customer and Product remain intact
                  +-- Transaction commits or rolls back
```

Checking payments lets the code express the domain rule. **The database FK remains the final line of defense** if another transaction creates a payment or an unhandled reference exists. To enforce an invariant under concurrency, locking/isolation or corresponding business synchronization mechanisms are needed; a `COUNT` query before delete does not prevent a race condition.

### 5.2. What might the SQL look like?

The provider may emit logically equivalent commands:

```sql
-- May need to SELECT children to handle cascade:
SELECT id, order_id, product_id, quantity, unit_price
FROM order_lines
WHERE order_id = ?;

-- Delete children before deleting parent to satisfy FK:
DELETE FROM order_lines WHERE id = ?;
DELETE FROM order_lines WHERE id = ?;

DELETE FROM purchase_orders WHERE id = ?;
```

This is **illustrative SQL**, not a guarantee of exact SQL count and order across all providers. There may be batching, version queries/checks, database optimizations, or other handling.

What must be verified is that **the OrderLine and PurchaseOrder rows are deleted per policy**, while `Customer`, `Product`, and historical data without deletion authority are preserved.

### 5.3. remove() does not mean already committed

```java
em.remove(order);
```

marks the entity as removed. SQL `DELETE` statements may execute only at flush or commit. If an FK, constraint, or optimistic lock fails, the error can surface later. The transaction must roll back on failure.

A service must not claim "permanently deleted" just because `remove()` did not throw an exception immediately.

## 6. Why not cascade REMOVE from OrderLine to Product?

Look at the relationship:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Product product;
```

`Product` represents a catalog record; it may be referenced by thousands of OrderLines. If you accidentally write:

```java
@ManyToOne(
    fetch = FetchType.LAZY,
    cascade = CascadeType.REMOVE
)
private Product product;
```

when deleting an OrderLine, the remove operation can propagate to `Product`. Consequences:

- Accidentally deleting a product still used in other orders.
- Foreign key errors because other orders still reference the product.
- Inconsistent reporting or catalog data.
- Deep propagation effects if Product has other cascade-configured relationships.

**Rule:** From **child to independent parent** or **from referencing entity to shared entity**, never propagate REMOVE by default.

This holds true even when the relationship is one-to-one: a `User.account` field might appear to point to a single account, yet if `Account` has its own security lifecycle, ownership must be clearly established before cascading deletion.

## 7. Why is cascade REMOVE on @ManyToMany dangerous?

Suppose students enroll in multiple courses:

```java
@Entity
public class Student {
    @Id
    private Long id;

    @ManyToMany
    private Set<Course> courses = new HashSet<>();
}
```

`Course` is an independent entity with many students. When deleting a Student, the system usually only wants to:

1. Delete Student's links from the join table.
2. Delete the Student row.
3. **Keep all Courses** because other students are still enrolled.

If you use:

```java
@ManyToMany(cascade = CascadeType.REMOVE)
private Set<Course> courses;
```

you have requested propagating **deletion of the Course entity**, not just the join table rows. This risks data loss. Moreover, cascade remove on this kind of association is not a portable choice under JPA's limitations.

### 7.1. Deleting a link is not deleting the target entity

Suppose the join table:

```sql
CREATE TABLE student_courses (
    student_id BIGINT NOT NULL REFERENCES students(id),
    course_id BIGINT NOT NULL REFERENCES courses(id),
    PRIMARY KEY (student_id, course_id)
);
```

Deleting Student#10 may require removing rows:

```sql
DELETE FROM student_courses
WHERE student_id = 10;
```

and then deleting Student#10. **You do not want**:

```sql
DELETE FROM courses
WHERE id IN (...);
```

Therefore, when reviewing many-to-many mappings, separate the questions **"delete the link?"** and **"delete the Course entity?"**. Cascade REMOVE answers the second question; it is not a general join-table cleanup tool.

If the link has its own attributes such as enrollment date or grade, you can use an `Enrollment` entity as a join entity with its own lifecycle, then design deletion rights per business rules.

## 8. Cascade REMOVE differs from orphanRemoval

This pair of concepts is often used interchangeably by mistake.

**`CascadeType.REMOVE`** takes effect when `remove()` is applied to the source entity and must propagate down to target entities.

**`orphanRemoval = true`** indicates that a child entity no longer linked to its owning parent must be treated as an orphan, typically via deletion on flush. This attribute is used on appropriate `@OneToOne` and `@OneToMany` mappings.

### 8.1. Two different operations

Suppose:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
```

When calling:

```java
em.remove(order);
```

JPA propagates remove to OrderLine. But if you only do:

```java
order.getLines().remove(line);
```

then **CascadeType.REMOVE alone is not an instruction to delete the line entity**. It is not triggered solely by `Collection.remove()`.

With:

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines;
```

when a managed line is removed from the owning association per the mapping, JPA can delete that line on flush.

### 8.2. Behavior comparison

| Business action | `cascade = REMOVE` | `orphanRemoval = true` |
| --- | --- | --- |
| Delete parent via `em.remove(parent)` | Propagates remove to children. | Per JPA rules, removing parent also removes targets in an owned association under orphan removal. |
| Remove a child from collection while keeping parent | Does not automatically issue remove(child) from CascadeType.REMOVE alone. | Removing child from owning relationship can schedule child deletion. |
| Replace child of `@OneToOne` | Does not necessarily delete old child. | Old child can be handled as an orphan. |
| Transfer a managed child to another parent | Cascade REMOVE does not auto-delete child merely for switching owners, absent other mechanisms. | **Do not rely on reassigning orphans**: removing as orphan then reassigning is not guaranteed portable. |

Key point: **You do not necessarily have to set both `cascade = REMOVE` and `orphanRemoval = true` to delete children when deleting the parent.** When `orphanRemoval = true` expresses appropriate ownership, JPA also requires removing target entities when the parent is removed. Nevertheless, many projects configure both to state intent clearly; understand their different triggers.

### 8.3. When should both be used?

If `PurchaseOrder` exclusively owns `OrderLine` instances, and business rules allow:

- Deleting an entire draft order and all its lines.
- Removing a single line inside a draft order and deleting that line record.

you can use:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE,
        CascadeType.REMOVE
    },
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

This is an appropriate configuration **when OrderLine cannot be transferred intact between orders and has no independent lifecycle**.

However, with `orphanRemoval = true`, if the application merely wants to transfer OrderLine from order A to order B, removing from A can cause it to be deleted. Choose a model of **moving the association** or **deleting and creating a new entity** per the domain; do not try to reparent an orphan as a portable JPA operation.

### 8.4. Helper to delete a draft line

A method in `PurchaseOrder` can be:

```java
public void removeLine(OrderLine line) {
    if (state != State.DRAFT) {
        throw new IllegalStateException("Order is not a draft");
    }
    if (lines.remove(line)) {
        line.assignOrder(null);
    }
}
```

This example assumes the relationship uses `orphanRemoval = true` and column `order_id` forbids `NULL`. JPA must process the orphan per deletion rules; **do not detach the association and flush as an `UPDATE order_id = NULL` if the business genuinely needs to delete the child**. In a mapping without orphanRemoval, setting `line.order = null` can violate the foreign key.

For an example to compile/run, the method and mapping must be added to the same `PurchaseOrder` version from Section 4; do not create two identically named entities in the project.

## 9. Transferring a child between parents: a signal to review ownership boundaries

Suppose an HR system:

```text
Department A ----> Employee#101
Department B ----> Employee#102
```

An employee can be transferred from Department A to Department B **while keeping the same ID**. Thus, the employee has a separate lifecycle and does not vanish simply because the old department is deleted.

An appropriate mapping is usually:

```java
@OneToMany(mappedBy = "department")
private List<Employee> employees;
```

and:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Department department;
```

**Do not default to CascadeType.REMOVE or orphanRemoval** from Department to Employee.

If the system needs to delete a department:

1. Check if any employees remain.
2. Transfer employees to an appropriate department, or reject deletion.
3. Delete the department once FKs/constraints are handled.

Do not configure cascade REMOVE just to make the database "auto-clean employees" when the domain actually needs to preserve employee records.

### 9.1. Children whose primary key depends on the parent

For an `OrderLine` with a composite primary key `(order_id, line_number)`, moving the line to another order means **changing a component of its primary key**. JPA does not guarantee mutating the primary key of an already persisted entity portably.

In that case, business rules usually need to **delete the line on the old order and create a new line on the target order**, or design an independent surrogate key if transfers preserving identity are required. This is also a clear sign that order lines have an order-dependent lifecycle.

## 10. @OneToOne: deleting dependent entities and avoiding accidental deletes

An example that can cascade delete is `UserAccount` with `PrivatePreferences`, if preferences belong exclusively to the user and have no independent meaning:

```java
@Entity
public class UserAccount {
    @Id
    private Long id;

    @OneToOne(
        mappedBy = "user",
        cascade = CascadeType.REMOVE,
        orphanRemoval = true
    )
    private PrivatePreferences preferences;
}
```

```java
@Entity
public class PrivatePreferences {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "user_id", unique = true)
    private UserAccount user;
}
```

This is **a minimal illustrative variant**, not a replacement for real application domain classes. If preference records only exist with the user, cascade remove can make sense; you may also need cascade PERSIST/MERGE depending on creation/editing workflows.

However, if the one-to-one relationship is `Employee ↔ IdentityDocument` and the document must be retained under legal regulations, deleting Employee **must not automatically delete the document**. One-to-one multiplicity is not a license to delete.

### 10.1. One-to-one does not automatically guarantee data has only one owner

`@OneToOne` expresses multiplicity in mapping, yet schema design needs appropriate unique constraints/FKs to protect the rule in the database. Furthermore, "currently unique" is not enough to prove the target entity lacks independent legal or historical value.

Always verify **relationship model**, **lifecycle**, and **retention obligations** together.

## 11. Cascade REMOVE and database ON DELETE CASCADE

One way to clean up child rows is letting the database handle it:

```sql
ALTER TABLE order_lines
DROP CONSTRAINT fk_lines_order;

ALTER TABLE order_lines
ADD CONSTRAINT fk_lines_order
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE;
```

When executing SQL to delete a `purchase_orders` row, the database automatically deletes referencing `order_lines` rows.

This **differs** from `CascadeType.REMOVE`:

| Criterion | CascadeType.REMOVE (JPA) | ON DELETE CASCADE (database) |
| --- | --- | --- |
| Processing layer | JPA provider and entity lifecycle | Database foreign-key constraint |
| When does it activate? | When remove is applied and cascade propagates | When SQL DELETE runs on parent |
| Needs managed child entities? | Provider executes per mapping; may need to load/resolve children | Database does not need Java entities |
| Child JPA lifecycle callbacks | Can participate per entity remove rules | Does not automatically trigger JPA `@PreRemove`/`@PostRemove` |
| Impact on persistence context | Provider can track removed entities | Java managed entities can become stale if DB deletes without JPA knowing |
| Automatically created when using CascadeType.REMOVE? | No | Exists only when the schema defines the constraint |
| Depends on JPA provider or DB? | Per JPA mapping and provider | Per DBMS, DDL, and foreign key capabilities |

**Do not assume `cascade = REMOVE` automatically generates `ON DELETE CASCADE`.** Likewise, having a database cascade does not mean JPA automatically invokes every child callback/handler.

### 11.1. Should both be used?

Only after understanding the provider and schema mechanics. Some providers have specific features to leverage database cascades to reduce SQL count, but consider:

- How will child entities already loaded in the persistence context be handled?
- Could the second-level cache hold data already deleted by the database?
- Which lifecycle callbacks/audits must run?
- Will child versions be checked as intended?
- Do domain events need to be emitted per child?

If the system relies on JPA callbacks per child, **pure database cascade cannot replace those callbacks**. If high-throughput bulk deletion is required without per-child lifecycles, database cascade can be a tool, provided cache management and transactions are designed explicitly.

## 12. Why are foreign keys an important safeguard?

A `@ManyToOne` association in Java cannot fully replace database integrity. When deleting:

```java
em.remove(order);
```

if a `payment_records.order_id` still references the order and the database forbids deletion, the FK will reject it.

**That is usually a message that the business deletion boundary has not been met**, not a reason to:

- Drop foreign keys.
- Add `ON DELETE CASCADE` to every table.
- Turn on `CascadeType.ALL` on every relationship.
- Catch the exception and report "deleted successfully."

Instead, decide whether:

1. Deletion must be rejected because historical data is critical.
2. An archive/soft-delete policy applies.
3. Dependent objects exist that are genuinely allowed to be deleted.
4. A workflow exists to reassign references or deactivate data.
5. Legal/accounting exceptions must be handled.

**Database constraints are the last line of defense**, yet must be combined with service rules to return meaningful business errors instead of exposing raw SQL errors to users.

## 13. Soft delete differs from cascaded hard delete

In systems requiring audit or retention, "deleting an order" may mean changing status:

```java
order.cancel();
```

or setting a timestamp:

```java
order.setDeletedAt(Instant.now());
```

Then the provider usually executes an `UPDATE`, **not `EntityManager.remove(order)`**. `CascadeType.REMOVE` **is not automatically triggered** merely by soft-deleting a field.

Database example:

```sql
ALTER TABLE purchase_orders
ADD COLUMN deleted_at TIMESTAMP NULL;
```

If only `deleted_at` is updated, the Order row still exists. OrderLines can be retained for audit, reporting, and recovery. Do not assume every soft delete must delete or soft-delete all relationships.

### 13.1. Soft delete requires query and association policies

A soft-delete system must define:

- Do normal queries filter `deleted_at IS NULL`?
- Does `find()` by ID expose soft-deleted records?
- Do links from Payment/Invoice to order remain valid?
- Is restore allowed, and what happens to deleted lines?
- Should unique constraints apply to soft-deleted rows too, or only active rows?
- Which data must be physically purged after the retention period?

Some JPA providers offer dedicated soft-delete support, but that is a separate feature from **standard `CascadeType.REMOVE`**. Do not assume JPA automatically soft-deletes children when the parent is marked deleted.

### 13.2. Domain policy matters more than cascade convenience

Confirmed orders, issued invoices, or payment transactions may have to persist for reconciliation. In this situation, rather than choosing:

```java
cascade = CascadeType.ALL
```

on every relationship, design explicit business states and allow physical deletion only for auxiliary data genuinely not needing retention.

## 14. Bulk delete is not the same as per-entity cascading remove

JPA supports JPQL bulk delete:

```java
int affected = em.createQuery(
        "DELETE FROM OrderLine l WHERE l.order.id = :orderId"
    )
    .setParameter("orderId", orderId)
    .executeUpdate();
```

Bulk JPQL delete usually **executes directly against the database**, bypassing many lifecycle rules of `EntityManager.remove()` on individual managed entities:

- Does not automatically invoke `@PreRemove`/`@PostRemove` for each child like standard entity removal.
- Does not automatically apply JPA cascades on associations from each deleted entity.
- Does not automatically synchronize managed entities already loaded in the persistence context.
- Does not implicitly check per-entity `@Version` according to the managed-instance removal model.

Therefore, if lifecycle callbacks and exact cascade boundaries are needed, **do not mechanically replace `em.remove(order)` with a bulk DELETE**.

### 14.1. Bulk delete ordering with foreign keys

If data must be deleted in order:

```text
1. DELETE order_lines WHERE order_id = ?
2. DELETE purchase_orders WHERE id = ?
```

this can be done with two bulk SQL/JPQL statements in the same transaction **when business rules and constraints allow**. However, recognize that:

- Bulk delete can bypass orphanRemoval/callbacks.
- Already loaded managed OrderLine/Order instances can become stale.
- If a PaymentRecord still references Order, deleting Order can still be rejected by FK.
- Cache consistency, locking, and auditing must be handled explicitly.

Do not use bulk delete to "wipe everything" just because there are many children. Decide beforehand **which objects actually belong within the deletable boundary**.

### 14.2. Bulk delete when nothing exists

`executeUpdate()` returns the count of affected entities per the bulk operation contract, not a list of callbacks. With a simple primary-key condition, a result of 0 usually reflects no matching data deleted. Do not treat every 0 as success if the business contract needs to know whether the ID existed or state changed concurrently.

## 15. Lifecycle callbacks, auditing, and deletion events

An entity can declare:

```java
@PreRemove
void beforeRemove() {
    // Callback logic belonging to JPA lifecycle.
}

@PostRemove
void afterRemove() {
    // Callback after remove operation per JPA.
}
```

If `CascadeType.REMOVE` propagates remove to child entities, child lifecycle callbacks can participate per JPA rules. Yet there are important limits:

- Callbacks are not proof that the transaction committed successfully.
- Callbacks are not safe places to send emails or external messages that cannot roll back.
- Bulk JPQL/native SQL and database `ON DELETE CASCADE` do not automatically trigger full JPA callbacks for each child.
- A large deletion can trigger many callbacks; they must be designed under control and comply with JPA limits.

If business rules require recording each deleted line, some options are:

1. Write audit records in the same transaction via an appropriate service/audit layer.
2. Use the provider's auditing mechanism with clear understanding of deletion cases.
3. Use database auditing/triggers with their own limits and policies.
4. Use a **transactional outbox** if post-commit events must be emitted to external systems.

**Do not use cascade REMOVE as a replacement for audit design.** Cascade's purpose is propagating lifecycle operations, not specifying which historical data to retain or which events to emit.

## 16. @Version and conflicts during deletion

For example, `PurchaseOrder` has:

```java
@Version
private Long version;
```

If two transactions operate on the same order concurrently:

```text
Transaction A                    Transaction B
-------------                    -------------
Read Order#100 version=2
                                 Read Order#100 version=2
                                 Confirm/change order state
                                 Commit version=3
A tries to delete Order#100 version=2
Can detect optimistic conflict
```

The provider can use version in the SQL delete statement or corresponding check and throw `OptimisticLockException` when state is stale.

### 16.1. Root @Version does not lock every child automatically

Version on PurchaseOrder helps detect conflicts **on the order**, yet does not automatically protect every business rule involving individual OrderLines, PaymentRecords, or non-JPA writers in all scenarios.

Another transaction can:

- Insert a PaymentRecord right after we checked `COUNT = 0`.
- Modify or delete a child via direct SQL.
- Create a new reference to the order while we intend to delete it.

FK constraints can cause deletion to fail, and isolation/locking strategies may need to be added. **Do not assume `@Version` on the parent suffices to make every condition across the entire graph atomic.**

### 16.2. Proper transaction error handling

If flush or commit raises `OptimisticLockException`, `PersistenceException`, or an FK error:

1. Roll back the active transaction if required by the runtime.
2. End/close the failed unit of work's EntityManager when appropriate.
3. Classify the outcome: not found, data changed, dependent references exist, system error.
4. Only retry in a new transaction when the operation is idempotent/safe and policy permits.

Do not catch every exception and return "deleted" or blindly retry indefinitely. That can mask a data protection rule that worked correctly.

## 17. Large-scale deletions and performance cost

Cascade REMOVE can be convenient and right for a small aggregate; however, for a parent with **tens of thousands of children**, deletion can cost:

- Queries loading or identifying children to delete.
- Many `DELETE` statements.
- Locks and prolonged transaction duration.
- Memory for materialized/cascaded entities.
- Per-entity callbacks, version checks, and cache handling.

`FetchType.LAZY` is not a switch that stops the provider from reading data when executing cascade REMOVE. If business rules delete a large aggregate, **measure SQL and inspect execution plans** before choosing a strategy.

Options to consider:

| Option | Strength | Trade-off |
| --- | --- | --- |
| JPA `remove(parent)` + cascade REMOVE | Compatible with entity lifecycle/callbacks/cascade per mapping. | Can incur many SELECTs/DELETEs on large graphs. |
| Database `ON DELETE CASCADE` | DB can handle dependent deletions efficiently per constraint. | Does not run JPA callbacks per child; can leave cache/context stale. |
| Ordered bulk JPQL/native deletes | Actively deletes many rows in fewer statements. | Bypasses per-entity lifecycle; must manage FK/context/audit/version. |
| Soft delete/archive then purge later | Reduces immediate impact and retains history per policy. | Complicates queries, retention, indexing, restoration. |

No option is "always optimal." For an aggregate of 5–20 children, JPA cascade is usually clear and sufficient. For millions of historical records, deleting directly alongside the aggregate inside a user request may be unsuitable; a separate archive/purge job may be better. Exact thresholds depend on workload, with no mandatory cutoff in JPA.

## 18. Child lifecycle in the same persistence context

An easily overlooked consequence of deleting a parent:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 100L);
List<OrderLine> lines = order.getLines();

em.remove(order);
```

After requesting removal:

- The parent is marked removed.
- OrderLines receive cascaded remove per mapping.
- Java objects `order` and `lines` may still be referenced by existing variables in memory.
- Reading a getter on the old object does not prove the database row still exists.
- SQL DELETEs may run at flush/commit.

Do not continue using a removed graph as active order data. If an API response is needed, **extract needed information into a DTO before deletion**, then commit and return the appropriate response.

### 18.1. Do not reuse a removed entity as a new entity

Once `remove(child)` has been called or a child has been cascade-REMOVEd, do not simply add the same instance back into another collection and expect JPA to automatically restore its identity/row.

A removed entity is not equivalent to a freshly `new` transient entity. Depending on operations, JPA lifecycle may have specific un-remove rules, yet **you should not design deletion/ownership-change workflows around reusing removed objects**.

### 18.2. Rollback does not restore a clean object graph in memory

If a transaction has flushed DELETEs and then rolled back, the database can restore rows, yet modified/removed Java objects should not be assumed to automatically return to a clean managed state.

With an application-managed EntityManager, the safe practice is ending the failed persistence context and reloading data in a new transaction when needed.

## 19. Deletion boundaries may depend on business state

On the same `PurchaseOrder → OrderLine` relationship, two policies may exist:

- **DRAFT Order:** can be physically deleted, along with its OrderLines.
- **CONFIRMED Order:** cannot be physically deleted due to audit, payment, shipped goods, or invoicing.
- **CANCELLED Order:** record is retained with updated status; purged only after retention period per policy.

`CascadeType.REMOVE` knows nothing of these state rules. It only means **if** JPA is asked to remove the order and cascade applies, the remove operation propagates to the order lines.

Therefore, policy must be checked beforehand:

```java
if (order.getState() != PurchaseOrder.State.DRAFT) {
    throw new IllegalStateException(
        "Confirmed or cancelled orders cannot be hard deleted"
    );
}

em.remove(order);
```

**Do not put the entire deletion decision inside annotations.** Annotations describe propagation mechanics; services/domain logic decide when calling remove is allowed.

## 20. Design in Spring Data JPA

In Spring Boot, a transactional service can be used:

```java
package com.example.shop;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderDeletionApplicationService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void deleteDraft(Long orderId) {
        PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new IllegalArgumentException("Order not found");
        }

        if (order.getState() != PurchaseOrder.State.DRAFT) {
            throw new IllegalStateException("Cannot delete this order");
        }

        Long payments = entityManager.createQuery(
                "SELECT COUNT(p) FROM PaymentRecord p " +
                "WHERE p.order.id = :id",
                Long.class
            )
            .setParameter("id", orderId)
            .getSingleResult();

        if (payments > 0) {
            throw new IllegalStateException("Payment history exists");
        }

        entityManager.remove(order);
    }
}
```

Assumes entities and transaction manager are configured in Spring. Since `order` is managed, `entityManager.remove(order)` is direct. `@Transactional` tells Spring to manage commit/rollback when calls pass through the transaction interceptor; **do not manually call `entityManager.getTransaction().begin()`** on a Spring/container-managed EntityManager.

In Spring Data JPA, `repository.delete(order)` typically ends up using the corresponding entity deletion mechanism; however, do not equate it with `deleteAllInBatch` variants or custom bulk deletes. Bulk methods can bypass per-entity cascade/lifecycle; choose based on actual intent and library version.

### 20.1. Classifying API results

A REST endpoint:

```text
DELETE /api/orders/100
```

may return:

| Business outcome | HTTP status commonly considered |
| --- | --- |
| Draft order deleted successfully | `204 No Content` |
| ID does not exist per access/tenant rules | `404 Not Found` |
| Order already confirmed or has payments; hard delete disallowed | `409 Conflict` |
| Caller lacks delete permission | `403 Forbidden` or existence-hiding policy |
| ETag/version mismatch per conditional request contract | `412 Precondition Failed` |
| Unexpected DB/transaction error | Do not return 204; handle system error appropriately |

Choose HTTP status codes per API contract, not one-to-one from JPA exception names. Especially, **never return success before the transaction commits**; FK or optimistic locking errors can surface at flush/commit.

## 21. Guide for evaluating deletion boundaries before mapping

Before adding `CascadeType.REMOVE`, answer these questions:

1. **Can the target entity exist when the source entity no longer exists?** If yes, do not auto-delete it.
2. **Is the target entity referenced or shared by multiple sources?** If yes, avoid deleting it via a single source.
3. **Does the target entity need to retain its ID, history, audit trail, or legal value?** If yes, consider keeping/archiving it.
4. **Does deleting the source genuinely mean deleting the target in the domain?** If merely unlinking, handle the association instead of removing the target.
5. **Do you need to remove an individual target while the source still lives?** If yes and the target is exclusively dependent, consider `orphanRemoval`.
6. **Can the target transfer from one owner to another?** If yes, do not default to orphanRemoval and evaluate delete authority case by case.
7. **Could targets be very numerous or deeply nested?** If yes, examine cascade cost and deletion strategy.
8. **Are there indirect relationships to shared entities?** Ensure cascade does not cross a boundary at another level.
9. **Are there foreign keys preserving historical data?** Treat them as domain and operational constraints to address, not constraints to blindly drop.
10. **Who has permission to request deletion, and which states are deletable?** JPA annotations do not replace authorization and business state checks.

Decision examples:

| Relationship | Reasoning recommendation | Why |
| --- | --- | --- |
| `Cart → CartLine` | Commonly consider REMOVE/orphanRemoval | CartLine only has meaning inside a cart. |
| `PurchaseOrder → OrderLine` | REMOVE possible for deletable orders | Lines belong to order, though deleting the whole order must check state and retention. |
| `PurchaseOrder → Customer` | No cascade REMOVE | Customer is independent and can have many orders. |
| `OrderLine → Product` | No cascade REMOVE | Product is shared in catalog. |
| `Student ↔ Course` | No cascade REMOVE | Two independent entities; delete links only when needed. |
| `User → PrivatePreferences` | REMOVE possible if privately owned | Preferences depend on User lifecycle in the domain. |
| `Department → Employee` | Usually no cascade REMOVE | Employees can transfer departments and keep identity. |
| `Invoice → PaymentTransaction` | Usually do not auto-delete | Financial records have separate lifecycles and retention rules. |
| `Project → Task` | Domain-dependent | Task may be an aggregate component or independent/transferable entity. |
| `BlogPost → Comment` | Policy-dependent | Comments may need moderation/independent audit, not always deleted alongside. |

These rows are analysis examples, not rigid laws. Another model may choose a different policy, as long as it is decided **deliberately**.

## 22. Misconceptions to avoid

### "The JPA owning side must hold cascade REMOVE"

False. The owning side governs foreign key mapping; domain ownership governs authority to delete another entity. `OrderLine.product` may be the FK owning side, yet **must not delete Product**.

### "@OneToMany should always cascade ALL"

False. One-to-many is merely cardinality. Children may live independently or need history retention. `ALL` includes REMOVE, REFRESH, and DETACH; enable only when all those operations fit.

### "Cascade REMOVE means removing from a collection deletes the child"

False. Cascade REMOVE propagates from a **remove operation on the source entity**. Removing a child from a relationship while keeping the parent is a different problem; it may require `orphanRemoval = true`.

### "orphanRemoval is always a good choice for every OneToMany"

False. If a child may switch owners while keeping its ID, orphan removal can mark it for deletion upon leaving the old parent. Do not assume orphan reparenting is guaranteed by providers.

### "FetchType.LAZY prevents deleting children because the collection isn't loaded"

False. LAZY adjusts fetching, not cascade requirements. The provider still processes children within the deletion scope.

### "Deleting Order automatically deletes Product because OrderLine references Product"

No, if the mapping lacks cascade REMOVE from OrderLine to Product. Multi-hop references alone do not grant deletion authority; that is what must be guarded against.

### "Deleting a Student should delete Course to clean up the join table"

False. Deleting links in the join table differs from deleting the Course entity; many-to-many is not where cascade REMOVE belongs by default.

### "ON DELETE CASCADE and CascadeType.REMOVE are the same"

False. Database cascade operates at the SQL layer, does not run per-child JPA callbacks, and can leave the persistence context stale.

### "Having CascadeType.REMOVE means foreign keys are unnecessary"

False. FKs protect data against non-JPA writers, application bugs, or race conditions. JPA cascade does not replace database constraints.

### "An entity being inside a collection means it may be deleted along with it"

False. A collection may represent shared data, reference lists, join tables, or independent objects. Examine lifecycle, not getters.

### "Bulk DELETE and em.remove(parent) always have the same effect"

False. Bulk operations bypass certain lifecycle/cascade/callback rules and do not auto-refresh managed state. Replace only after designing for those differences.

### "Deleting the parent is finished as soon as remove() returns"

False. FK, lock, or constraint errors can occur at flush/commit. Transaction boundaries and rollback on failure are required.

### "A soft-delete field triggers CascadeType.REMOVE"

False. Updating a `deletedAt` column is not `EntityManager.remove()`. Soft-delete rules for children must be defined separately.

### "@Version on parent locks the entire graph automatically"

Not necessarily. Concurrency on other entities, newly inserted FKs, and non-JPA writers require separate strategies. Version supports optimistic locking per entity/mapping state, not a distributed transaction over the whole graph.

## 23. Guided practice exercises

### Exercise 1 — Shopping cart and products

Suppose:

```text
Cart#10
  +-- CartLine#1 -> Product#100
  +-- CartLine#2 -> Product#101
```

**Question:** Where should deleting Cart#10 cascade REMOVE?

**Explanation:** Cascade REMOVE can go to CartLine#1 and CartLine#2 if cart lines belong exclusively to the cart. **Do not** cascade REMOVE from CartLine to Product because Product belongs to the catalog and has an independent lifecycle.

### Exercise 2 — Student and Course

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses;
```

**Question:** When deleting a Student, what risk does this configuration carry?

**Explanation:** `ALL` includes REMOVE. Deleting Student can propagate deletion to Course, causing loss of shared data or FK errors. Remove REMOVE/ALL and manage links without deleting Course.

### Exercise 3 — Removing an order line without deleting the order

```java
order.getLines().remove(line);
```

**Question:** With only `cascade = REMOVE`, does this statement definitely delete OrderLine?

**Explanation:** No. Cascade REMOVE is not triggered merely by mutating a Java collection. If the child should be deleted upon leaving its owner, appropriate orphanRemoval and bidirectional mapping/sync are needed, or an explicit `em.remove(line)` call when the domain allows.

### Exercise 4 — Transferring Employee between two Departments

Department A manages Employee#101. The Employee is transferred to Department B.

**Question:** Should `orphanRemoval = true` be used on `Department.employees`?

**Explanation:** Usually no. The Employee is transferred, not terminated in lifecycle. Removing from A must not mean automatically deleting the Employee.

### Exercise 5 — Deleting an Order with an existing PaymentRecord

Order#100 is DRAFT yet already has a payment record. `PaymentRecord.order` has an FK to Order with no database cascade.

**Question:** On `em.remove(order)`, what can happen?

**Explanation:** JPA may cascade-delete OrderLines, yet deleting Order can be rejected by the FK from PaymentRecord at flush/commit. The transaction must roll back; the application should check business rules and keep payment history. Do not enable cascade REMOVE across PaymentRecord to bypass the constraint.

### Exercise 6 — Deleting a parent with 50,000 children

An aggregate contains 50,000 children and has per-child audit callbacks.

**Question:** Should it immediately be replaced with database ON DELETE CASCADE for speed?

**Explanation:** Not mechanically. Database cascade does not automatically run per-child JPA callbacks. Decide audit requirements and execution strategy, test SQL/locking plans, and consider background purging or a suitable database audit/outbox mechanism.

### Exercise 7 — Soft-deleting an order

Service runs:

```java
order.cancel();
```

and commits without calling remove.

**Question:** Does CascadeType.REMOVE automatically delete lines?

**Explanation:** No. This is a status update. Orders and lines should usually stay intact to reflect history; if dependent data should react to status changes, separate business logic is needed.

### Exercise 8 — Multi-level cascade

```text
Order -> OrderLine -> Product -> Supplier
```

Order→OrderLine has REMOVE, while Line→Product and Product→Supplier do not have REMOVE.

**Question:** Does deleting Order require deleting Product or Supplier?

**Explanation:** No. Cascade follows associations with appropriate propagation configured; the boundary stops at OrderLine, keeping Product/Supplier independent.

### Exercise 9 — Detached entity

The application receives a detached `PurchaseOrder` from an old request and wants to delete it.

**Question:** Should `em.remove(detachedOrder)` be called?

**Explanation:** No. `remove()` requires a managed entity. A controllable approach is reloading Order by ID in a transaction, checking state/permissions/related data, and then removing it.

### Exercise 10 — Two concurrent transactions

A checks that Order#100 has no Payments yet. B creates a PaymentRecord and commits right before A flushes the delete.

**Question:** Is A's `COUNT = 0` check sufficient?

**Explanation:** No. There is a race condition. The FK can block deletion and transaction A must roll back; properly enforcing the policy may require locking/isolation/coordinating payment creation and order deletion workflows.

## 24. Self-check questions

**1. What is the primary condition for enabling `CascadeType.REMOVE`?**

The source entity genuinely has the authority to end the target entity's lifecycle in the domain, and usage fits the relationship/mapping.

**2. Does `@OneToMany` by itself prove the parent owns the child's lifecycle?**

No. Relationship cardinality does not determine deletion authority. You must evaluate whether data is shared, transferable, or retained for history.

**3. How does JPA's owning side differ from domain ownership?**

The owning side controls association/foreign key mapping. Domain ownership governs lifecycle and data deletion authority.

**4. Which cascade types are in `CascadeType.ALL`?**

`PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, `DETACH`.

**5. Should deleting a Product delete OrderLines merely because `OrderLine.product` is `@ManyToOne`?**

No. Product usually has an independent lifecycle and is referenced in many places.

**6. Why avoid REMOVE on `@ManyToMany`?**

Because deleting one source entity does not mean the other side's entity, which can be shared, must also be deleted; furthermore, this usage is not a safe portable choice under JPA.

**7. What trigger differentiates `CascadeType.REMOVE` from `orphanRemoval = true`?**

REMOVE propagates when the source entity is removed; orphanRemoval handles a child removed from an owning relationship.

**8. Does database `ON DELETE CASCADE` execute JPA `@PreRemove` on every child?**

No. DB cascade operates at SQL level and does not invoke child JPA callbacks automatically.

**9. What should happen when deleting an order that has payment history?**

Usually hard delete must be rejected, or archived/status-changed per policy. Never auto-delete payments just to bypass FKs.

**10. Does `FetchType.LAZY` block cascade REMOVE?**

No. Fetching and cascading are two independent mechanisms. The provider still processes removal per mapping.

**11. Is bulk JPQL DELETE equivalent to calling remove on each managed entity?**

No. Bulk delete has limitations regarding cascades, callbacks, versioning, and the persistence context.

**12. Why not return success immediately after `em.remove()`?**

Because the delete SQL may execute only at flush/commit and fail due to FKs, constraints, or concurrency.

## 25. Key takeaways

**`CascadeType.REMOVE` is a delete-operation propagation tool, not a directive to "delete everything linked."** When applied in JPA, base it on **data lifecycle ownership boundaries**: child entities that genuinely depend on the owner and may be deleted with it; referenced/shared entities like Customer, Product, Course, or PaymentTransaction must not be deleted simply for appearing in the object graph.

In **exclusively owned `@OneToMany` or `@OneToOne`** relationships, REMOVE can be appropriate. On **shared `@ManyToOne` and `@ManyToMany`** relationships, do not cascade REMOVE out of habit. **JPA's owning side** only governs FK management, unlike business **lifecycle ownership**.

Also distinguish **CascadeType.REMOVE** when deleting the source entity, **orphanRemoval** when removing a child from an owning relationship, database **ON DELETE CASCADE**, and **soft delete** updating business state. Transactions, foreign keys, optimistic locking, auditing, and retention requirements can all restrict deletion authority, even when a JPA mapping is syntactically valid.

A safe design starts with the question: **If entity A disappears, must entity B genuinely disappear permanently with it?** Only after clearly determining the answer and ownership boundaries should you place `CascadeType.REMOVE` on the appropriate association, verify impact across the graph, and coordinate deletion inside the right transaction.
