# Optional relationships and the difference between optional and nullable

## 1. A single-valued association can be present or absent

In Hibernate ORM, a **single-valued association** (*to-one association*) is an entity property referencing at most one other entity. Two common types are:

- **`@ManyToOne`:** many source entities can point to the same target entity. For example, many orders belong to one customer.
- **`@OneToOne`:** each source entity links to at most one target entity and vice versa, depending on the ownership roles of the two sides. For example, an employee has at most one access card.

Not every relationship is mandatory. An order **must** have a customer, but **may** not use a coupon. A new employee **may** not have an access card yet. This distinction affects how mappings are declared in Java, how Hibernate handles entity state, and how foreign keys are designed in the database.

Two attributes that frequently appear together are:

```java
@ManyToOne(optional = false)
@JoinColumn(nullable = false)
private Customer customer;
```

At first glance, `optional = false` and `nullable = false` seem to say the same thing: "cannot be empty." In reality, they have **different focuses**:

> **`optional` expresses whether the link is required in the object/persistence model; `nullable` describes whether the link column allows `NULL` when mapped to the relational schema.**

To design properly, you need to understand **mapping-level rules**, **foreign key values in the table**, and **actual constraints in the database**. All three must align with business rules.

## 2. Viewing a relationship through Java and database models

Suppose the `PurchaseOrder` entity has two links:

```java
private Customer customer; // Required.
private Coupon coupon;     // Optional.
```

In Java, both `customer` and `coupon` are **object references**; syntactically in the language, either reference can hold `null`. Hibernate/JPA needs metadata to know which relationship **may be absent** in the model, and how to store that state in the database.

```mermaid
flowchart LR
    O["PurchaseOrder<br/>customer: Customer<br/>coupon: Coupon?"]
    C["Customer<br/>id = 17"]
    P["Coupon<br/>id = 8"]
    O -->|"required"| C
    O -.->|"optional"| P
```

In the schema:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE coupons (
    id BIGINT PRIMARY KEY,
    code VARCHAR(40) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    coupon_id BIGINT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT fk_order_coupon
        FOREIGN KEY (coupon_id) REFERENCES coupons(id)
);
```

Sample data:

| purchase_orders.id | customer_id | coupon_id | Meaning |
|---|---|---|---|
| 101 | 17 | `NULL` | Order with a customer, no coupon used |
| 102 | 17 | 8 | Order with a customer and coupon number 8 |

Here:

- The `customer_id NOT NULL` column indicates an order **must always store a customer key**.
- The `coupon_id NULL` column allows **having no coupon key**.
- The **foreign key constraints** check that any non-`NULL` ID references a valid target record.
- A `NULL` in `coupon_id` means **absence of a link**, unlike storing a non-existent ID.

With a standard foreign key, `NULL` is allowed when the column is nullable; non-null values are verified against the referenced table. If the column lacks a real FK constraint, the database could store an "orphan" ID, which is **not** the meaning of an optional relationship.

## 3. @ManyToOne(optional = ...): required or optional relationship

Example declaration:

```java
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;

@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;

@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "coupon_id", nullable = true)
private Coupon coupon;
```

`@ManyToOne(optional = true)` allows the association to have no target entity. `@ManyToOne(optional = false)` declares the association as **required** in the persistence model.

The default value of `optional` for `@ManyToOne` is **`true`**. That means writing only:

```java
@ManyToOne
private Coupon coupon;
```

treats the link as optional at the annotation level unless other mapping/configuration factors dictate otherwise. In real-world code, however, **explicit declarations** are clearer, especially for required associations.

### Impact of optional=false

When marking a relationship as required:

1. **Model:** a valid entity is expected to have a reference to the target entity.
2. **Hibernate ORM:** the provider can use this information in mapping processing, flushing, and certain association/fetch optimizations.
3. **Schema generation:** the provider may infer non-nullability (disallowing `NULL`) when generating schema, even if other column attributes are not fully declared.
4. **Actual data:** to guard against SQL statements executed outside the ORM, the schema must actually have `NOT NULL` and the appropriate FK.

**`optional = false` does not turn Java into a non-null language.** You can still write `order.setCustomer(null)` if a setter permits it; errors may only appear when validation/flush/database checks run.

### Impact of optional=true

A relationship declared optional can validly be in the state:

```java
order.setCoupon(null);
```

If `coupon_id` is allowed to be `NULL` in the schema and the entity is managed, Hibernate can update the FK to `NULL` on flush/commit. This **does not delete the `Coupon` entity**; it only detaches the link from the order.

For optional relationships, define the business meaning of `null` clearly. For instance, "no coupon" differs from "expired coupon" or "coupon with an ID that was deleted from the database." Those states must not be conflated.

## 4. @OneToOne(optional = ...): adding uniqueness constraints

`@OneToOne` also has an `optional` attribute, defaulting to **`true`**.

For example, an employee might not yet have an access card issued:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;

@Entity
public class Employee {
    @Id
    @GeneratedValue
    private Long id;

    @OneToOne(optional = true)
    @JoinColumn(name = "access_card_id", nullable = true, unique = true)
    private AccessCard accessCard;

    protected Employee() {}
}
```

In the relational model, the `employee` table (or actual table name per naming strategy) can contain:

```sql
access_card_id BIGINT NULL UNIQUE
```

and a foreign key `access_card_id` referencing `access_cards(id)`.

Here there are **two independent constraints**:

- **Optionality:** `access_card_id` can be `NULL` because the employee does not have a card yet.
- **Uniqueness:** if a card is assigned, one card cannot be attached to multiple employees in a one-to-one relationship.

The behavior of a unique constraint with multiple `NULL` values can differ across DBMSs. For example, PostgreSQL by default allows multiple `NULL` values in a standard unique constraint; some systems need specific syntax/indexes to implement the desired rule. Thus you must check the **actual database DDL**, rather than inferring behavior from `unique = true`.

### optional=false in @OneToOne

If every employee is required to have a card:

```java
@OneToOne(optional = false)
@JoinColumn(name = "access_card_id", nullable = false, unique = true)
private AccessCard accessCard;
```

The model requires every employee to link to a card, and each card to be assigned to at most one employee. However, **a one-to-one relationship does not automatically require every card to have an employee**; that is a reverse-direction rule requiring separate design.

### How do @OneToOne and @ManyToOne differ?

A `@ManyToOne` allows multiple orders to share a coupon. A `@OneToOne` pairs with a unique FK column to prevent multiple owners from pointing to the same target entity. **`optional` works similarly in expressing an absent link, while one-to-one adds the uniqueness constraint**.

## 5. @JoinColumn(nullable = ...): describing foreign key nullability

`@JoinColumn` maps the column used to join two tables. For a single-valued association where the source entity owns the FK:

```java
@ManyToOne
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

`nullable = false` indicates that the `customer_id` column cannot be `NULL` when Hibernate uses that metadata to generate the schema. The default value of `JoinColumn.nullable` is **`true`**.

**What to distinguish:**

- `@JoinColumn(nullable = false)` speaks to **the join column's characteristic in the database/DDL**.
- `@ManyToOne(optional = false)` or `@OneToOne(optional = false)` speaks to **whether the association is required in the model**.
- A column with only `NOT NULL` and no **FOREIGN KEY** can still hold an ID number that does not exist in the target table.

In JPA, `@JoinColumn` also has `name`, `referencedColumnName`, `unique`, `foreignKey`, and other attributes to express the relationship structure. Place `nullable` on the **side owning the FK column**, not mistakenly on a side with only `mappedBy`.

### How does it differ from @Column(nullable)?

`@Column(nullable = false)` normally applies to **columns holding basic values**:

```java
@Column(name = "order_number", nullable = false)
private String orderNumber;
```

`@JoinColumn(nullable = false)` applies to **FK columns linking to another entity**:

```java
@ManyToOne(optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Do not use `@Column` instead of `@JoinColumn` to describe an entity association. The two annotations map different kinds of data.

## 6. Matrix of optional and nullable

Conceptually, we can picture four cases:

| `optional` on association | `nullable` on join column | Intended meaning | Assessment |
|---|---|---|---|
| `true` | `true` | Link may be absent; FK can be `NULL` | **Consistent** for optional relationships |
| `false` | `false` | Link must exist; FK cannot be `NULL` | **Consistent** for required relationships |
| `true` | `false` | Java mapping allows missing link, but DB requires FK | **Contradictory**, may fail when saving `null` |
| `false` | `true` | Mapping requires link, yet column metadata allows `NULL` | **Contradictory**, risks bad data if DB lacks constraint |

This is a **conceptual matrix for recognizing business requirements**. Actual DDL output when declaring contradictory values **is not guaranteed to be a mechanical combination**: Hibernate may infer non-nullability from `optional = false` or other mapping constraints, depending on version and association structure. Therefore, do not expect `optional = false, nullable = true` to reliably generate a nullable column.

### Contradiction case 1: optional=true but DB NOT NULL

Suppose the mapping is:

```java
@ManyToOne(optional = true)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

and the database has `customer_id NOT NULL`. The application can still assign `customer = null` in Java, yet on insert/update Hibernate/the database may reject it because the FK column is required. Java code says "may have no customer," while the schema says "must always have an ID." The result is an inconsistent data contract.

### Contradiction case 2: optional=false but actual schema is nullable

Suppose:

```java
@ManyToOne(optional = false)
@JoinColumn(name = "customer_id", nullable = true)
private Customer customer;
```

Even if the annotation includes `nullable = true`, Hibernate may still decide the column needs `NOT NULL` when generating DDL, because `optional = false` expresses a required association. If the schema is created **outside Hibernate** and still allows `NULL`, there is a risk that other SQL tools will write rows that are invalid under the ORM model.

The solution is not guessing which annotation "wins", but **aligning the business meaning**, updating the mapping, and bringing the **actual schema** into agreement using migrations.

### Why declare both?

Example:

```java
@ManyToOne(optional = false, fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Declaring both helps readers of the code understand both intents:

1. The association must have a target entity in the persistence model.
2. The FK column must have a value in the database.

In applications with migrations, this also acts as **living documentation** to cross-check against actual `NOT NULL` and FK constraints.

## 7. Complete example: an order with a required customer and an optional coupon

The following example uses Hibernate ORM with Jakarta Persistence annotations. The code focuses on the associations; constructors, getters, and setters are included to the extent needed for practice.

### 7.1. Customer

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 120)
    private String name;

    protected Customer() {}

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
```

### 7.2. Coupon

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "coupons")
public class Coupon {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "code", nullable = false, unique = true, length = 40)
    private String code;

    protected Coupon() {}

    public Coupon(String code) {
        this.code = code;
    }

    public Long getId() {
        return id;
    }
}
```

### 7.3. PurchaseOrder

```java
package com.example.orders;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @ManyToOne(fetch = FetchType.LAZY, optional = true)
    @JoinColumn(name = "coupon_id", nullable = true)
    private Coupon coupon;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer) {
        if (customer == null) {
            throw new IllegalArgumentException(
                "A purchase order must have a customer"
            );
        }
        this.customer = customer;
    }

    public void applyCoupon(Coupon coupon) {
        this.coupon = coupon; // null means removing the coupon.
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public Coupon getCoupon() {
        return coupon;
    }
}
```

Mapping meaning:

- `PurchaseOrder.customer` is a **required** `@ManyToOne`; Hibernate maps it to non-null `customer_id`.
- `PurchaseOrder.coupon` is an **optional** `@ManyToOne`; the `coupon_id` foreign key is allowed to be null.
- `fetch = FetchType.LAZY` controls the reference loading strategy, **not optionality**.
- `cascade = CascadeType.ALL` is not declared on these links. `Customer` and `Coupon` are usually entities with independent lifecycles that can be referenced by many orders.

### 7.4. Persisting an order without a coupon

Assume a `Customer` with ID 17 is already saved:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Customer customer = session.getReference(Customer.class, 17L);

        PurchaseOrder order = new PurchaseOrder(customer);
        // order.getCoupon() == null is valid.
        session.persist(order);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

`getReference(...)` can create a proxy/reference without immediately querying the record; the example assumes customer ID 17 **exists**. If it does not exist, referencing it can cause an error when accessing the proxy or when the database checks the FK. `getReference` is not a method for guaranteeing ID validity.

Expected result in `purchase_orders`:

```text
id    customer_id    coupon_id
...   17             NULL
```

### 7.5. Attaching and then detaching a coupon

Assume both the order and the coupon already exist:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        PurchaseOrder order =
            session.find(PurchaseOrder.class, orderId);
        Coupon coupon = session.find(Coupon.class, couponId);

        if (order == null || coupon == null) {
            throw new IllegalArgumentException(
                "Order or coupon does not exist"
            );
        }

        order.applyCoupon(coupon);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

To detach the coupon in another transaction:

```java
PurchaseOrder order =
    session.find(PurchaseOrder.class, orderId);
order.applyCoupon(null);
// Commit the transaction surrounding this operation.
```

Because `coupon_id` is nullable, Hibernate can update the FK to `NULL`. **The Coupon record is not deleted**: other orders can still use it.

## 8. Are @NotNull, @Basic(optional=false), and nullable the same?

There are multiple annotations that "disallow null," yet they belong to different layers:

| Declaration | Used for | Main effect |
|---|---|---|
| `@ManyToOne(optional = false)` | To-one association | Link to target entity is required in the mapping |
| `@OneToOne(optional = false)` | To-one association | One-to-one link is required on the property side |
| `@JoinColumn(nullable = false)` | FK column | Describes link column nullability for mapping/schema |
| `@Basic(optional = false)` | Basic attribute | Basic property is required per JPA mapping |
| `@Column(nullable = false)` | Basic column | Describes data column nullability for schema |
| `@NotNull` | Validated bean/field/property | Validates the object when Jakarta Validation is enabled |
| SQL `NOT NULL` | Database column | Database constraint rejecting `NULL` on insert/update |
| SQL `FOREIGN KEY` | FK column | Checks that non-null values point to a valid target record |

Basic attribute example:

```java
@Basic(optional = false)
@Column(name = "order_number", nullable = false)
private String orderNumber;
```

Entity association example:

```java
@ManyToOne(optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

The two snippets look similar in form, but differ in the kind of data mapped: **a basic value** versus **an entity reference**.

### Jakarta Validation's @NotNull

You can add:

```java
import jakarta.validation.constraints.NotNull;

@NotNull
@ManyToOne(optional = false, fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

When validation is invoked, `@NotNull` reports a violation if `customer` is `null`. In configurations integrated with Hibernate Validator, validation can be triggered before persist/update events.

However:

- Adding `@NotNull` alone **does not prove** the database already has `NOT NULL`.
- `@NotNull` checks whether the reference is null; it **does not replace an FK** to guarantee the customer ID exists in the database.
- Validation integration, validation groups, and execution timing can vary.
- Database constraints remain the final line of defense when data is written via SQL or other applications.

For required relationships, you can combine checks in constructors/services, `optional=false` mappings, and database constraints. Each layer handles a different responsibility.

## 9. Optional does not mean FetchType.LAZY

The following two declarations describe two completely different dimensions:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
private Customer customer;

@ManyToOne(fetch = FetchType.EAGER, optional = true)
private Coupon coupon;
```

- `optional`: **May the target entity be absent?**
- `fetch`: **When does Hibernate intend to load the linked data?**

A required relationship can still be lazy, and an optional relationship can still be eager.

When accessing a lazy association outside a closed Session, you can encounter a `LazyInitializationException` if the proxy/collection needs a query. Setting `optional=false` does not guarantee the association has already been loaded. Conversely, `optional=true` does not force Hibernate to always emit a `LEFT JOIN` in every query.

### Optional one-to-one and lazy loading

`@OneToOne` has more complex lazy loading edge cases than `@ManyToOne`, especially on the **non-FK-owning side** (`mappedBy`). If Hibernate does not yet know whether the other side has a linked record, it may need a query to determine "target entity exists" vs. "null," or require appropriate bytecode enhancement/proxy support.

In some configurations and versions, `optional=false` lets Hibernate rely on guaranteed existence to optimize proxy creation. This **does not mean** merely setting `optional=false` makes every `@OneToOne(fetch=LAZY)` automatically lazy as expected. Verify actual SQL, fetch plans, and behavior on your Hibernate version.

More importantly, do not declare `optional=false` just to optimize lazy loading when business logic **actually allows the relationship to be absent**. Doing so causes metadata to misrepresent the domain.

## 10. Owning side and inverse side in bidirectional relationships

In a bidirectional `@OneToOne`, the **owning side** is usually the side with the FK column declaring `@JoinColumn`; the other side uses `mappedBy`.

For example, `Employee` owns the `access_card_id` FK:

```java
@Entity
public class Employee {
    @Id
    private Long id;

    @OneToOne(optional = true)
    @JoinColumn(name = "access_card_id", unique = true)
    private AccessCard accessCard;
}
```

Inverse side:

```java
@Entity
public class AccessCard {
    @Id
    private Long id;

    @OneToOne(mappedBy = "accessCard")
    private Employee employee;
}
```

This is a condensed mapping snippet focusing on the relationship. A real application requires proper constructors and lifecycle handling.

**Which side determines the FK?** In this example, `Employee.accessCard` determines `employee.access_card_id`. Modifying only `accessCard.setEmployee(employee)` on the inverse side without updating the owning side does not guarantee Hibernate updates the FK as intended.

### What does optional mean on the inverse side?

Suppose an access card may not yet be issued to an employee. On `AccessCard.employee`, `optional=true` expresses "this card may not have an employee yet." It **does not create an `employee_id` column in the `access_cards` table**, because the FK column lives in the `employee` table.

When you need to ensure a card **must be assigned to an employee**, you cannot simply set `optional=false` on the inverse side and expect the database to automatically generate all constraints. That is a cross-table invariant; you must review **FK placement, uniqueness, NOT NULL, and data creation workflows**. A `NOT NULL` FK `employee.access_card_id` ensures every employee has a card, yet **does not ensure every access card has an employee**.

Rule to remember: **`optional` describes the relationship on the property; FK nullability depends on the actual column and the owning side.**

## 11. @OneToOne with a shared primary key (@MapsId)

Another one-to-one mapping pattern uses the child entity's primary key simultaneously as the foreign key to the parent entity. For example, `UserProfile` has no independent ID: `user_profiles.user_id` is both the PK and the FK to `users.id`.

```java
@Entity
@Table(name = "user_profiles")
public class UserProfile {
    @Id
    private Long id;

    @MapsId
    @OneToOne(optional = false, fetch = FetchType.LAZY)
    @JoinColumn(name = "user_id", nullable = false)
    private User user;

    protected UserProfile() {}

    public UserProfile(User user) {
        this.user = user;
    }
}
```

Illustrative schema:

```sql
CREATE TABLE user_profiles (
    user_id BIGINT PRIMARY KEY,
    CONSTRAINT fk_profile_user
        FOREIGN KEY (user_id) REFERENCES users(id)
);
```

In this design, `user_id` is a **primary key**, so it naturally cannot be `NULL`. `@MapsId` indicates that the profile's identity depends on the referenced user. The relationship from **profile to user** is required.

However, the **reverse direction** can still be optional: not every user has created a profile yet.

```java
// Inside the User entity:
@OneToOne(mappedBy = "user", fetch = FetchType.LAZY, optional = true)
private UserProfile profile;
```

That a `UserProfile` must have a `User` **does not imply** every `User` must have a `UserProfile`. When reading optionality, always ask clearly: "**which direction's** property are we evaluating?"

**Note:** The example assumes `User` is an entity with a `Long id` primary key declared in the project; corresponding JPA annotation imports are omitted in this snippet to focus on the mapping.

## 12. Optional, JOINs, and SQL queries

An optional relationship makes the choice of JOIN type noticeably significant. Suppose a query fetches orders and coupons.

### INNER JOIN filters out orders without a coupon

```java
List<PurchaseOrder> ordersWithCoupon =
    session.createQuery(
        "select o from PurchaseOrder o join o.coupon c",
        PurchaseOrder.class
    ).getResultList();
```

In relational semantics, `join o.coupon` is an **inner join**. Orders with `coupon_id = NULL` have no matching coupon row and are excluded from the results.

### LEFT JOIN retains orders without a coupon

```java
List<PurchaseOrder> allOrders =
    session.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join o.coupon c",
        PurchaseOrder.class
    ).getResultList();
```

`left join` retains orders without a coupon. `distinct` in the example is not strictly necessary because a single-valued association does not multiply rows the way a collection join can; it is shown as valid query syntax.

### Querying orders without a coupon

```java
List<PurchaseOrder> withoutCoupon =
    session.createQuery(
        "from PurchaseOrder o where o.coupon is null",
        PurchaseOrder.class
    ).getResultList();
```

When an association uses a simple FK as shown, `is null` finds rows with an absent link. Hibernate translates this expression into appropriate SQL based on the mapping and dialect.

### Does optional=false make every query use INNER JOIN?

There is no such simple guarantee. `optional` is association metadata; the actual join type is determined by **the query, fetch plan, data access path, and Hibernate's optimization strategy**. Choose `JOIN` or `LEFT JOIN` in queries based on your data goals rather than relying entirely on annotations.

## 13. Setting null, deleting the target entity, and deleting the owner are three different actions

Consider `PurchaseOrder.coupon`:

### Setting the association to null

```java
order.applyCoupon(null);
```

This means **detaching the link**. When Hibernate synchronizes and the FK is nullable, `coupon_id` is updated to `NULL`. The `Coupon` record remains intact.

### Deleting the Coupon

```java
session.remove(coupon);
```

This requests **deleting the Coupon entity**. If orders still reference it and the database has an FK, the operation may fail. Having a nullable `coupon_id` column **does not mean** the database automatically sets all FKs to `NULL` when deleting a coupon.

To have the database automatically clear links when the target entity is deleted, the schema must configure an appropriate mechanism—such as `ON DELETE SET NULL` on the FK if supported—or the application must explicitly update referencing records. Any such policy must be designed consistently with the ORM.

### Deleting the PurchaseOrder

```java
session.remove(order);
```

Deleting the owner does not implicitly delete the `Customer` or `Coupon` it references. With `@ManyToOne`, **especially avoid indiscriminate `CascadeType.REMOVE`**: a customer or coupon may be used by many other orders.

### @OneToOne and orphanRemoval

`@OneToOne` supports `orphanRemoval = true` when the target entity is truly a **lifecycle-dependent component of the owner**, such as a profile not permitted to exist independently. Yet `orphanRemoval` does not mean the same thing as `optional`:

- `optional` describes **whether the link can be absent**.
- `orphanRemoval` describes **whether to delete the child entity when detached from the association**.

Do not enable `orphanRemoval` for an entity that is shared or needs to exist independently.

## 14. Databases with bad data or legacy configurations

A nullable association does not mean invalid FKs are acceptable:

```text
purchase_orders:
  id = 103, coupon_id = 9999

coupons:
  no coupon with id = 9999
```

If the database has an actual foreign key constraint, that state will be prevented. If the constraint is missing or disabled, Hibernate may error when loading the link, depending on fetch mode and data.

Certain Hibernate-specific configurations, such as `@NotFound(action = NotFoundAction.IGNORE)`, can instruct the provider to treat a broken reference as `null` in certain cases. That is a workaround for corrupted data with consequences for fetching/SQL, **not the standard way to model an optional association**. Data with "orphan" FKs should be fixed at the root cause: schema constraints, migrations, and write workflows.

### Soft delete cases

Sometimes `customer_id` is non-`NULL`, yet the `Customer` entity is marked `deleted = true` and filtered out of queries. That is an **entity visibility concern under business rules**, which does not automatically turn the association into an optional one. When designing soft deletes, specify clearly whether historical data remains referenced and how filters affect association loading.

## 15. Common mistakes when designing optional relationships

### Mistake 1: Declaring optional=false and forgetting the schema

```java
@ManyToOne(optional = false)
private Customer customer;
```

The mapping expresses the right intent, but if the pre-existing schema allows `NULL`, another application can still insert rows missing a customer. Cross-check migrations and real database constraints.

### Mistake 2: Using @Column(nullable=false) on an association

```java
// Not the way to declare an FK column for @ManyToOne:
@ManyToOne
@Column(nullable = false)
private Customer customer;
```

Use `@JoinColumn(nullable = false)` to describe the FK of a to-one association.

### Mistake 3: optional=true while code assumes it is always non-null

```java
String couponCode = order.getCoupon().getCode();
```

If the order has no coupon, `getCoupon()` can return `null` and throw a `NullPointerException`. Handle the no-coupon branch:

```java
Coupon coupon = order.getCoupon();
String couponCode = coupon == null ? null : coupon.getCode();
```

`optional=true` does not automatically change the property into `java.util.Optional<Coupon>`; the association usually remains a `Coupon` reference that may be `null`.

### Mistake 4: Thinking nullable=true allows FKs pointing to non-existent records

`nullable=true` only permits `NULL` in the column. Non-null FKs must be valid if the database enforces referential integrity.

### Mistake 5: Detaching an association by deleting the shared entity

If you want to remove a coupon from an order, update `coupon_id` to `NULL`; do not call `remove(coupon)` unless business logic genuinely intends to delete the coupon from the system and all references are handled.

### Mistake 6: Equating optional with cascade

A required association **does not mean** persisting the owner automatically persists a new target entity. For instance, creating a `PurchaseOrder` pointing to a transient `Customer` without persisting the customer first or configuring proper cascade will still error. Optionality and cascade answer two different questions.

### Mistake 7: Thinking @OneToOne with a unique FK is required in both directions

A unique FK + `NOT NULL` guarantees the **owner** links to a valid target and each target is referenced by at most one owner. It does not guarantee **every target** has an owner.

### Mistake 8: Using optional=false to force lazy loading

If an association can genuinely be absent, declaring `false` creates false metadata and can cause data errors. Optimize fetching using version-appropriate mapping/query/enhancement choices rather than altering business semantics just to get a loading strategy.

## 16. Migrating from an optional to a required relationship

Originally, an order might not yet be assigned to an employee in charge:

```sql
assignee_id BIGINT NULL
```

Following a business change, all new orders and existing data require an employee. Simply changing the annotation to:

```java
@ManyToOne(optional = false)
@JoinColumn(name = "assignee_id", nullable = false)
private Employee assignee;
```

**is not enough** if the existing database already contains `NULL`. A transition process is normally needed:

1. **Assess existing data:** how many rows have `assignee_id IS NULL`, and are there any invalid FKs?
2. **Establish reassignment rules:** pick a valid employee per record or define how to handle unassignable records.
3. **Update write paths:** reject new orders missing an assignee at the API/service layer.
4. **Backfill data:** update old rows so none are missing the link.
5. **Apply constraints:** add `NOT NULL` on the FK, verify the foreign key constraint and required indexes.
6. **Sync mappings:** switch to `optional=false`, `nullable=false`, validation, and matching test data.
7. **Roll out in sequence:** in multi-instance/multi-service systems, ensure old writers do not keep inserting `NULL` rows while the migration runs.

PostgreSQL example **after** full backfill:

```sql
ALTER TABLE purchase_orders
    ALTER COLUMN assignee_id SET NOT NULL;
```

This command illustrates changing nullability, assuming `assignee_id` already exists. If any `NULL` values remain in existing rows, the database will reject applying `NOT NULL`.

### Changing from required to optional

Conversely, if business rules allow omitting the assignee, the steps may include:

1. Update domain/service logic to accept an unassigned state.
2. Change mapping to `optional=true` and `nullable=true`.
3. Migrate to drop the `NOT NULL` constraint on the column.
4. Adjust queries, null handling, and reports: inner joins may exclude unassigned records.

When relaxing constraints, audit existing logic that assumed every order always had an assignee to avoid `NullPointerException` or inaccurate metrics.

## 17. Queries, performance, and consistency

### 17.1. Nullable FKs and query plans

Databases can still use indexes on nullable FKs. Whether to create a separate index on `coupon_id` or `customer_id` depends on the workload:

- Frequently querying `WHERE customer_id = ?`: an index on `customer_id` can help.
- Frequently joining to `coupons`: an FK index helps certain query patterns.
- `WHERE coupon_id IS NULL`: index effectiveness depends on the DBMS, data distribution, and statistics.

`nullable=true` does not define an index by itself. `unique=true` in one-to-one can affect index/constraint structures; inspect the actual schema.

### 17.2. Early validation vs. late constraints

Having a constructor check `customer != null` reports errors close to the data source:

```java
public PurchaseOrder(Customer customer) {
    this.customer = Objects.requireNonNull(
        customer, "customer is required"
    );
}
```

However, values can still be altered via other update paths, reflection, or external data. Schema `NOT NULL` + FK remain mandatory safeguards to preserve integrity across multiple writers.

### 17.3. Persistence context state and flush

In a Session managing `PurchaseOrder`:

```java
PurchaseOrder order = session.find(PurchaseOrder.class, orderId);
order.applyCoupon(null);
```

Hibernate may emit `UPDATE purchase_orders SET coupon_id = NULL ...` at flush time. `flush()` **is not commit**; if the transaction rolls back, uncommitted changes are discarded in the database.

For required relationships, temporarily leaving the association null on an object may not throw immediately on assignment, yet fail when the ORM/validation/database checks at the appropriate point. Do not rely on "no exception yet" to conclude the state is valid.

### 17.4. Optionality does not guarantee the target entity is eagerly loaded

If a service needs to return customer or coupon details in a JSON response, proactively use an appropriate fetch plan, join fetch, or DTO projection. Closing the Session and then accessing a lazy proxy can cause initialization errors. Mapping a relationship as required or optional only addresses link existence, not whether the data is already loaded.

## 18. Practice exercise: required and optional relationships in a system

Design a customer support application with three entities:

- `SupportTicket`: a ticket **must** belong to a `Customer`.
- `SupportTicket`: a ticket **may not yet be assigned** to an `Agent`.
- `Agent`: each agent **may** have a dedicated `Workstation`, and each workstation can be assigned to at most one agent.

### Mapping requirements

1. `SupportTicket.customer` is `@ManyToOne(optional=false)`, foreign key `customer_id NOT NULL`.
2. `SupportTicket.assignee` is `@ManyToOne(optional=true)`, foreign key `assignee_id NULL`.
3. `Agent.workstation` is `@OneToOne(optional=true)`, nullable and unique foreign key.
4. The database has FK constraints, including on nullable columns.
5. Queries fetching unassigned tickets must also find records with `assignee_id NULL`.

### Suggested mappings

```java
@Entity
public class SupportTicket {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @ManyToOne(fetch = FetchType.LAZY, optional = true)
    @JoinColumn(name = "assignee_id", nullable = true)
    private Agent assignee;
}
```

```java
@Entity
public class Agent {
    @Id
    @GeneratedValue
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = true)
    @JoinColumn(
        name = "workstation_id",
        nullable = true,
        unique = true
    )
    private Workstation workstation;
}
```

The two snippets omit constructors and getters to focus on the annotations; `Customer` and `Workstation` are assumed to be entities with appropriately mapped primary keys.

Querying unassigned tickets:

```java
List<SupportTicket> unassigned =
    session.createQuery(
        "from SupportTicket t where t.assignee is null",
        SupportTicket.class
    ).getResultList();
```

When wanting both unassigned tickets and assigned agent details:

```java
List<SupportTicket> tickets =
    session.createQuery(
        "select t from SupportTicket t " +
        "left join fetch t.assignee",
        SupportTicket.class
    ).getResultList();
```

Here `left join fetch` preserves tickets without an agent and eagerly loads the association for assigned tickets. Actual fetch plans should still be tailored carefully when data is large or many other associations exist.

### Self-check questions

1. If you set `@ManyToOne(optional=true)` for `customer` while `customer_id` is `NOT NULL`, are the two layers aligned?
2. If you detach `assignee` from a ticket, is the `Agent` entity deleted?
3. If you add `@NotNull` on `customer`, does that replace the FK constraint?
4. If `workstation_id` is nullable and unique, can an agent lack a workstation? Can one workstation be assigned to two agents?
5. Why can a query using an inner join with `assignee` drop unassigned tickets?

**Guided answers:** (1) No; (2) no, only the ticket's FK changes; (3) no; (4) yes, an agent can lack one, but a workstation cannot be assigned simultaneously to two agents if uniqueness is enforced; (5) an inner join excludes rows without a matching target record.

## 19. Design principles to remember

1. **`@ManyToOne(optional = false)` and `@OneToOne(optional = false)`** state that the association is required in the persistence model.
2. **`@JoinColumn(nullable = false)`** states that the FK column cannot be `NULL` in the schema when the constraint is actually applied.
3. **Align mapping metadata with the schema:** required relationships normally need both `optional=false` and a `NOT NULL` FK; optional relationships normally use `optional=true` and a nullable FK.
4. **A nullable FK still needs a foreign key constraint:** `NULL` means no link; a non-existent ID is corrupt reference data.
5. **One-to-one adds uniqueness, which does not imply bidirectional requirement.** Distinguish the FK-owning side from the `mappedBy` side.
6. **Optionality does not determine cascade, orphan removal, or lazy/eager fetching.** These are independent mechanisms.
7. **Clearing a reference is not deleting the target entity.** `setCoupon(null)` and `remove(coupon)` have very different effects.
8. **Validation supplements, schema protects:** constructors, `@NotNull`, `optional=false`, `NOT NULL`, and `FOREIGN KEY` all contribute to keeping data valid across layers.
9. **When changing business rules, migrate both data and schema.** Java annotations do not fix historical data on their own.

When examining a single-valued association, ask two questions in order: **"In business terms, is this property allowed to have no target entity?"** to choose `optional`; then **"In the table, is the foreign key allowed to be NULL and do constraints properly protect it?"** to choose `nullable`, FKs, and migrations. Answering those two questions separately ensures the Java model and the database always express the same rule.

### References

- [Hibernate ORM User Guide — Associations](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#associations)
- [Hibernate ORM User Guide — Many-to-one](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#associations-many-to-one)
- [Hibernate ORM User Guide — One-to-one](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#associations-one-to-one)
- [Jakarta Persistence — Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — ManyToOne](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/ManyToOne)
- [Jakarta Persistence API — JoinColumn](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/JoinColumn)
