# Handling Associations to New Unsaved Entities

## 1. Scenario: Entity A References Unsaved Entity B

In applications using Jakarta Persistence (JPA), entities often link to one another via `@ManyToOne`, `@OneToOne`, `@OneToMany`, or `@ManyToMany`. A common situation is when a program creates **two new objects** with `new`, links them in memory, yet calls `EntityManager.persist()` on only **one** object.

For example, a new order references a new customer:

```java
Customer customer = new Customer("Mai Nguyen");
PurchaseOrder order = new PurchaseOrder(customer);

// Only asks JPA to save Order:
entityManager.persist(order);
```

If `PurchaseOrder.customer` is a `@ManyToOne` relationship **without cascade `PERSIST`**, JPA does not automatically save `Customer`. When the ORM needs to write the foreign key, it may encounter a **transient/new** object that has no corresponding row and is not managed. The outcome can be an exception related to "unsaved transient instance", a foreign key constraint error, or another synchronization failure, depending on mapping, provider, and flush timing.

**Core point:** creating a Java object and assigning it to a relationship attribute **does not mean** that object has been persisted.

```text
Java Memory                                 Database
─────────────────────────                   ──────────────────────
new PurchaseOrder                              purchase_orders
    customer ──────────> new Customer           customers
                          (not persisted)

em.persist(order), no cascade PERSIST
          |
          v
Order can become managed
Customer remains NEW (not managed)
          |
          v
When synchronizing FK: missing valid record/ID for Customer
```

To handle this properly, you must know **each entity's lifecycle**, **the owning side of the relationship**, and **the persistence propagation policy**. This lesson focuses on handling associations pointing to new unsaved entities, especially when combining new entities with entities already existing in the database.

## 2. Distinguishing Three Types of Objects Before Handling Associations

Before deciding whether to call `persist`, `merge`, or `find`, determine which state the target object at the end of the relationship is actually in.

| State | How It Commonly Appears | Tracked by Current EntityManager? | What to Remember |
|---|---|---|---|
| **New/transient** | `new Customer(...)` | No | Not yet added to persistence context; not auto-INSERTed merely by being referenced |
| **Managed** | `em.find(...)`, `em.persist(newEntity)` | Yes | Provider tracks changes; can be used as an association target within the same context |
| **Detached** | Loaded in an old context, after `detach`/`clear`/`close` | No | May represent an existing row, yet the object is not currently managed |
| **Removed** | `em.remove(managedEntity)` | Not in normal managed state | Marked for deletion; new references to it may be invalid |

An object having a non-null ID **is not enough** to infer it is managed or even that it exists in the database. Conversely, a new entity using a self-assigned UUID can already have an ID value before persist while still being transient.

### 2.1. Checking Managed State with `contains`

```java
Customer customer = new Customer("Mai Nguyen");

System.out.println(em.contains(customer)); // false.

em.persist(customer);

System.out.println(em.contains(customer)); // true.
```

`EntityManager.contains(entity)` checks whether **that exact instance** is managed in the current persistence context. It does **not** check whether a database row exists or whether another entity has the same ID.

`contains=false` can mean new, detached, removed, or managed in another context. Therefore, never use a naive rule like "if `!contains`, call persist" when data could be detached.

### 2.2. Why Is an Association to a Transient Entity a Problem?

In a relational database, an association usually corresponds to a **foreign key** or **join table**. To save `Order.customer`, the database needs a valid foreign key value:

```text
customers
+----+--------------+
| id | full_name    |
+----+--------------+
| 10 | Mai Nguyen   |
+----+--------------+

purchase_orders
+----+-------------+
| id | customer_id |
+----+-------------+
| 42 |          10 |------> customers.id
+----+-------------+
```

If `Customer` has not been persisted and the ID is database-generated, when constructing the graph:

```java
Customer customer = new Customer("Mai Nguyen");
System.out.println(customer.getId()); // null with generated Long ID.
```

There is no established `customer_id` for the ORM to populate into the order row. JPA needs either to **persist Customer before/together under a suitable plan**, or **use an existing managed Customer**, or change the model so the relationship can temporarily have no target.

## 3. A Classic Error Example with `@ManyToOne`

Consider these two entities.

**`Customer.java`**

```java
package com.example.shop.domain;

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

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    protected Customer() {
    }

    public Customer(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Invalid customer name");
        }
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
```

**`PurchaseOrder.java`**

```java
package com.example.shop.domain;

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

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Customer customer) {
        if (customer == null) {
            throw new IllegalArgumentException("Customer is required");
        }
        this.customer = customer;
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }
}
```

Illustrative PostgreSQL schema:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);
```

### 3.1. Code That Only Persists Order

```java
Customer customer = new Customer("Mai Nguyen"); // transient
PurchaseOrder order = new PurchaseOrder(customer); // transient

em.getTransaction().begin();

em.persist(order); // Order is requested to persist.

em.flush();         // Missing Customer easily surfaces here.
em.getTransaction().commit();
```

There is no `cascade=PERSIST` on `PurchaseOrder.customer`, nor `em.persist(customer)`. Thus, calling `em.persist(order)` **is not interpreted as asking JPA to also create the customer**.

In Hibernate, one error variant is commonly described with a message like:

```text
object references an unsaved transient instance
save the transient instance before flushing
```

Providers may use different exception/message types, or detect the error right at `persist` instead of waiting for `flush`. With a `NOT NULL` foreign key, the database can also reject an INSERT lacking a valid FK. Do not rely on a specific Hibernate exception name when writing portable JPA logic.

### 3.2. Why Can the Error Appear at Flush Time?

`persist` first changes the **JPA lifecycle**: moving an entity from new to managed. The ORM may not send SQL immediately on that method call line. At `flush` or transaction commit, the provider must synchronize the object graph into `INSERT`/`UPDATE` statements and requires valid foreign keys.

With `GenerationType.IDENTITY`, the ORM usually needs to INSERT to receive the ID from the database, so some operations may occur earlier. With `SEQUENCE`, the ORM can often obtain the ID before INSERT. **Do not assume every provider will report the error at the exact same point.**

```text
new Customer + new Order
          |
    em.persist(Order)
          |
          v
Persistence context accepts Order
          |
          +--- cascade PERSIST to Customer? --- Yes ---> Persist Customer
          |                                       |
          No                                      |
          |                                       |
          v                                       v
At flush, customer_id is needed                FK can be established
          |
          v
Transient reference/constraint error if no valid target
```

In this example, the fix should be based on the **business meaning of Customer**, not solely on avoiding the exception.

## 4. Solution 1: Explicitly Persist the Target Entity

If the service is responsible for **creating both a new Customer and a new PurchaseOrder**, manage the two persistence operations explicitly:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    Customer customer = new Customer("Mai Nguyen");
    em.persist(customer);

    PurchaseOrder order = new PurchaseOrder(customer);
    em.persist(order);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This Java SE snippet illustrates an `EntityManager` configured with `RESOURCE_LOCAL` transactions. Running it requires importing `jakarta.persistence.EntityTransaction` and an open `EntityManager em`. In Jakarta EE or Spring, transactions may be container/framework-managed.

Logical order explained:

1. Create transient `Customer`.
2. Call `persist(customer)`, making `Customer` managed.
3. Create `Order` referencing the **managed** `Customer`.
4. Call `persist(order)`.
5. At flush/commit, the ORM can order the Customer and Order creation operations so the FK points to a valid row.

It is not mandatory to call `em.flush()` after `persist(customer)` in every case just to get the ID. With `IDENTITY`, the provider handles when INSERT is needed; with `SEQUENCE`, the ID can be allocated beforehand. When both objects are managed in the same context and the relationship is mapped properly, the ORM has enough information to schedule dependent saves.

### 4.1. Advantages of Explicit Persist

- **Clear business intent:** the service genuinely creates a Customer, then creates an Order.
- **No global cascade policy changes:** suitable when `Customer` is an entity with an independent lifecycle.
- **Operational control:** allows validating uniqueness, authorization, and rules before saving.
- **Easy to distinguish creation vs. reuse:** new customers are persisted; existing customers are loaded by ID.

Real-world example: an Order may be deleted while the Customer must remain for viewing history or placing future orders. Therefore, do not attach `CascadeType.ALL` to `Order.customer` just to auto-save new customers; `ALL` includes `REMOVE`, which could cause deleting an Order to request deleting the Customer.

### 4.2. Distinguishing a "New Target" from an "Existing Target"

If a request supplies the `customerId` of an existing customer, **do not construct a fake `new Customer(...)` and try to persist it**:

```java
// Not a safe way to link an existing customer:
Customer customer = new Customer("Name from client");
// customer is just a new object, not recognized as an existing row.
```

Instead:

```java
Customer customer = em.find(Customer.class, customerId);

if (customer == null) {
    throw new IllegalArgumentException("Customer not found");
}

PurchaseOrder order = new PurchaseOrder(customer);
em.persist(order);
```

With `find`, `Customer` becomes managed in the current context. Applications can also use `getReference` when only the FK is needed and proper missing-row handling exists, though a reference is **not** proof the database has the row.

## 5. Solution 2: Use `cascade=PERSIST` for Lifecycle-Dependent Entities

In some relationships, persisting a parent and new children **is a single business operation**. For example, an `Order` is created along with multiple `OrderLine` items; lines have no meaning without belonging to an `Order`.

Here, `cascade=CascadeType.PERSIST` can accurately express the rule:

> When requesting to persist Order, propagate persist to new OrderLines belonging to the relationship.

### 5.1. Bidirectional Order–OrderLine Mapping

**`PurchaseOrder.java` — key parts for this example**

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public void addLine(OrderLine line) {
        if (line == null) {
            throw new IllegalArgumentException("Invalid line");
        }
        lines.add(line);
        line.setOrder(this);
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

**`OrderLine.java`**

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false, length = 64)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid line data");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
```

The example uses the corresponding imports `jakarta.persistence.*` and `java.util.List`, `java.util.ArrayList`, `java.util.Collections`.

**Two independent things must be right:**

- `cascade=PERSIST` on `PurchaseOrder.lines` propagates the save operation from parent to children.
- `OrderLine.order` is the **owning side** of the `order_lines.order_id` FK because it declares `@ManyToOne` and `@JoinColumn`. The `addLine` helper must set this field.

Having cascade without setting `line.order = order` **does not guarantee the foreign key is written**. Setting `line.order` without persisting the child/cascading **does not guarantee the child is saved**. Both responsibilities must be fulfilled.

### 5.2. Build the Whole Graph Then Persist Once

```java
PurchaseOrder order = new PurchaseOrder();

OrderLine keyboard = new OrderLine("KEYBOARD", 1);
OrderLine mouse = new OrderLine("MOUSE", 2);

order.addLine(keyboard);
order.addLine(mouse);

em.getTransaction().begin();
try {
    em.persist(order); // PERSIST cascades to keyboard and mouse.
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
```

With the mapping above, the intent is **one new Order with two new OrderLines**. Both parent and children enter the persistence lifecycle via `persist(order)` and cascade.

A corresponding schema:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id)
);
```

The ORM needs to create `Order` to establish its ID and then write the order lines with the appropriate `order_id`. The exact SQL sequence depends on generator, dialect, and provider; logically, it should only commit when FK constraints are satisfied.

### 5.3. Why Is Cascade Usually Placed from Parent to Child?

Because `OrderLine` **belongs to Order's lifecycle**, creating an Order with its lines is a single cohesive use case. Conversely, an `Order` referencing a `Customer` is usually an **association to a reused entity**. Both relationships can be expressed with JPA annotations, yet **cascade must reflect lifecycle ownership**, not merely foreign key direction.

| Relationship | Does Target Entity Have an Independent Lifecycle? | Initial Persist Policy |
|---|---|---|
| Order → Customer | Usually yes | Persist Customer explicitly if creating new; find managed Customer if existing |
| Order → OrderLine | Usually no | Cascade `PERSIST` from Order to lines can be reasonable |
| UserAccount → Dedicated UserPreferences | Usually no | Cascade `PERSIST` over `@OneToOne` can be reasonable |
| BlogPost → Shared Tag | Yes | Find/persist Tag separately; do not blindly cascade `ALL` |
| Project → ProjectMembership | Membership depends on Project, User is independent | Can cascade to Membership; do not cascade remove to User |

These suggestions depend on the domain. A system may have different rules, yet **you should never enable cascade just to silence a transient error** when data lifecycles do not permit it.

## 6. Understanding `CascadeType.PERSIST`, `ALL`, and Other Cascade Types

A JPA relationship annotation can declare:

```java
@OneToMany(cascade = CascadeType.PERSIST)
private List<OrderLine> lines;
```

Related cascade types:

| CascadeType | Operation on Source Entity | Propagated Effect |
|---|---|---|
| `PERSIST` | `em.persist(parent)` | Persists new target entities per association |
| `MERGE` | `em.merge(parent)` | Merges target entity state per merge semantics |
| `REMOVE` | `em.remove(parent)` | Removes target entities with matching relationship |
| `REFRESH` | `em.refresh(parent)` | Refreshes related entities |
| `DETACH` | `em.detach(parent)` | Detaches related entities |
| `ALL` | All operations above | Includes `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH` |

**`CascadeType.ALL` is not synonymous with `PERSIST`.** It also propagates `REMOVE`, which can cause unintended data deletion.

Example:

```java
// Evaluate carefully: deleting Order can cascade-delete Customer.
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
```

If `Customer` is referenced by multiple Orders, this policy is usually inappropriate.

### 6.1. Cascade Only Acts Through Declared Relationships

If `Order` references `Customer`, yet cascade is only declared from `Customer` to `Address`, persisting `Order` **does not automatically propagate** across every path in the object graph.

JPA evaluates cascades strictly along mapped associations and by operation type. It does not recursively `persist` every object reachable by Java references regardless of annotations.

### 6.2. Cascade and Owning Side Are Two Different Concepts

```text
Persist parent ──────────> CascadeType.PERSIST ───> Child entity becomes managed

Write foreign key ───────> Owning side of association ─> Correct FK column
```

For example, `@OneToMany(mappedBy="order", cascade=PERSIST)` on the inverse side can still propagate persist, yet **the FK is governed by `OrderLine.order`**. Cascade does not "move ownership" to the side declaring it.

### 6.3. Orphan Removal Is Not a Way to Save New Entities

`orphanRemoval=true` is a mechanism to delete a child entity **when removed from a lifecycle-owning relationship**, not a substitute for `cascade=PERSIST`.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

In this example:

- `cascade=PERSIST` supports **creating** `OrderLine` along with `Order`.
- `orphanRemoval=true` supports **deleting** `OrderLine` when the line is managed and removed from the association under appropriate semantics.

A new `OrderLine` added and then removed from the list before ever being persisted should not be treated as a managed orphan that JPA will definitely delete. Orphan removal has state limitations with new/detached/removed entities. Understand the states rather than expecting annotations to resolve every variant automatically.

## 7. When the Parent Entity Is Already Managed and a New Child Is Added

Order and OrderLine are not always created in a single shot. An Order may already exist in the database and be managed:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);

OrderLine newLine = new OrderLine("HEADSET", 1);
order.addLine(newLine);
```

Here:

- `order` is managed if `find` found it and the context is active.
- `newLine` is initially transient.
- `order.addLine(newLine)` modifies the **in-memory object graph**, setting the owning side via the helper.
- If the mapping has cascade `PERSIST`, JPA can propagate persistence to the child per cascade rules when `persist`/flush executes.
- Do not rely on `em.contains(newLine)` becoming `true` immediately **right after the `addLine` call**: merely adding to a Java collection is not a direct `EntityManager` command.

If the service wants to control precisely when the child becomes managed, a clear approach is:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);

if (order == null) {
    throw new IllegalArgumentException("Order does not exist");
}

OrderLine newLine = new OrderLine("HEADSET", 1);
order.addLine(newLine);

em.persist(newLine); // Explicit, independent of when cascade is traversed.
```

This runs inside an appropriate transaction and still needs the helper setting `newLine.order`. Calling `em.persist(order)` when `Order` is already managed can also apply cascade PERSIST across the relation; however, calling persist on a managed parent is not a new-parent creation operation.

**A controllable practice:** when adding a new child to an existing aggregate, pick one clear convention: cascade through a properly designed aggregate or explicitly persist the child in the service. Do not confuse "adding an element to a list" with "ensuring the child row is INSERTed".

## 8. `@ManyToOne` to a New Entity: Why Be Cautious with Cascade?

### 8.1. Case Where Target Has an Independent Lifecycle

For example, a new employee is assigned to a department that was also just created. Both entities are new, yet `Department` has an independent lifecycle from `Employee`. Placing `cascade=ALL` on `Employee.department` means deleting an Employee could attempt to delete a Department containing many other employees.

```java
@Entity
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
    private Department department;
}
```

A service creating a department and then an employee can do:

```java
Department department = new Department("Engineering");
em.persist(department);

Employee employee = new Employee("An", department);
em.persist(employee);
```

Case selecting an existing department:

```java
Department department =
    em.find(Department.class, requestedDepartmentId);

if (department == null) {
    throw new IllegalArgumentException("Department does not exist");
}

Employee employee = new Employee("An", department);
em.persist(employee);
```

These two snippets only illustrate operation ordering; `Department` and `Employee` need appropriate constructors/mappings in a project. The key point: **the service decides when to create Department**, instead of letting `Employee` take responsibility for `Department`'s lifecycle.

### 8.2. Can You Place Cascade PERSIST on ManyToOne?

In JPA annotations, `cascade = PERSIST` can be declared on `@ManyToOne` if semantics warrant it. However, that means persisting `Employee` can request persisting the referenced `Department`. You must answer:

- Does `Employee` truly "own the creation" of `Department`?
- Can `Department` already exist and be shared?
- Might business code ever receive a detached `Department` instead of a new one?
- Do you want `Employee` to auto-create a `Department` if a code is not found? Does that obey uniqueness/concurrency rules?

In particular, cascade `PERSIST` is not a default upsert tool. A detached `Department` with an ID does not become "a new Department to create"; trying to persist it can throw an error or violate PK constraints, depending on state and provider.

## 9. `@OneToOne`: New Entity Dependent on Parent

A case suited for cascade is a new account with its own profile. `UserProfile` is not shared across multiple `UserAccount`s.

**`UserAccount` owns the FK to profile (one simple option):**

```java
@Entity
@Table(name = "user_accounts")
public class UserAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(
        cascade = CascadeType.PERSIST,
        fetch = FetchType.LAZY,
        optional = false
    )
    @JoinColumn(
        name = "profile_id",
        unique = true,
        nullable = false
    )
    private UserProfile profile;

    protected UserAccount() {
    }

    public UserAccount(UserProfile profile) {
        this.profile = Objects.requireNonNull(profile);
    }
}
```

**`UserProfile` needs no back-reference for a unidirectional mapping:**

```java
@Entity
@Table(name = "user_profiles")
public class UserProfile {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected UserProfile() {
    }

    public UserProfile(String displayName) {
        this.displayName = displayName;
    }
}
```

Creating new:

```java
UserProfile profile = new UserProfile("Mai");
UserAccount account = new UserAccount(profile);

em.persist(account); // PERSIST cascades to profile.
```

The provider can save `Profile` first to obtain `profile.id` and then save `Account` with `profile_id`; the transaction must ensure a valid FK. The `profile_id` column in `user_accounts` has `UNIQUE` so one `Profile` cannot be linked as the profile of multiple accounts.

Do not assume `@OneToOne` automatically implies cascade; omitting `cascade=PERSIST` leaves an account referencing a new profile facing the same transient problem as other relationships. Additionally, a `@OneToOne` sharing a primary key via `@MapsId` has a different mapping and requires managing derived identity appropriately.

## 10. `@ManyToMany`: Linking to a New Object in a Shared Set

For example, an article has many tags and a tag can be attached to many articles. Mapping:

```java
@Entity
public class Article {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "article_tags",
        joinColumns = @JoinColumn(name = "article_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    private Set<Tag> tags = new HashSet<>();

    public void addTag(Tag tag) {
        tags.add(tag);
    }
}
```

`Tag` has a key and unique name:

```java
@Entity
@Table(name = "tags",
       uniqueConstraints = @UniqueConstraint(
           name = "uq_tag_code",
           columnNames = "code"))
public class Tag {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 64)
    private String code;

    protected Tag() {
    }

    public Tag(String code) {
        this.code = code;
    }
}
```

When creating an `Article` with an unsaved `Tag`:

```java
Article article = new Article();
Tag tag = new Tag("jpa");

article.addTag(tag);

em.persist(article); // No cascade PERSIST to Tag in this mapping.
```

When writing the join table, the provider needs a valid `tag_id`. If `Tag` is transient, this is also an association to an unsaved new entity.

### 10.1. Handling When Tag Is Genuinely New

```java
Tag tag = new Tag("jpa");
em.persist(tag);

Article article = new Article();
article.addTag(tag);
em.persist(article);
```

The `Tag` entity is managed separately and `Article` merely references it. On flush, JPA can write `tags`, `articles`, and `article_tags` rows according to dependency order.

### 10.2. Handling When Tag Already Exists

You should not try to create a new `Tag` every time a user enters `"jpa"`. Look up the `Tag` by normalized code within the transaction and use the managed instance:

```java
Tag tag = em.createQuery(
        "select t from Tag t where t.code = :code",
        Tag.class
    )
    .setParameter("code", "jpa")
    .getSingleResult();

article.addTag(tag);
em.persist(article);
```

`getSingleResult()` can throw `NoResultException` if not found, so a real service must handle the "tag not found" branch and create a new `Tag` **according to business policy**. With concurrent transactions creating the same tag code, the database `UNIQUE(code)` constraint must protect data; checking in Java does not eliminate race conditions.

### 10.3. Why Usually Not Cascade REMOVE on ManyToMany?

A `Tag` may belong to thousands of Articles. Adding `cascade=ALL` to `Article.tags` means deleting one `Article` could propagate `REMOVE` to `Tag`; this is usually semantically wrong.

Creating a new `Tag` in the same service and adding it to `Article` **does not require** enabling delete cascade. For shared relationships, prefer persisting the target explicitly or retrieving a managed target; keep `Article` and `Tag` lifecycles independent.

## 11. New Entities and Detached Entities Are Two Different Problems

A common bug source is an API passing in an object with an ID that is not managed in the current context.

### 11.1. Detached Can Carry the ID of an Existing Row

```java
Customer detached;

EntityManager em1 = emf.createEntityManager();
try {
    detached = em1.find(Customer.class, 10L);
} finally {
    em1.close();
}

// In another persistence context:
EntityManager em2 = emf.createEntityManager();
```

`detached` may carry ID 10 and full data, yet `em2.contains(detached)` is false. This is **not** a new `Customer` that should be passed to `em2.persist(detached)`.

If you only want `Order` to reference customer ID 10, load the managed instance:

```java
Customer managedCustomer =
    em2.find(Customer.class, detached.getId());

if (managedCustomer == null) {
    throw new IllegalArgumentException("Customer does not exist");
}

PurchaseOrder order = new PurchaseOrder(managedCustomer);
em2.persist(order);
```

This avoids persisting a detached object and avoids merging the entire `Customer` state just to obtain the foreign key.

### 11.2. `merge` Copies State; It Does Not Make the Argument Managed

```java
Customer detached = /* obtained from closed context */ ...;

Customer managed = em.merge(detached);

System.out.println(em.contains(detached)); // false.
System.out.println(em.contains(managed));  // true.
```

`merge` returns the corresponding managed instance. The argument remains detached. In a graph with associations, `cascade=MERGE` can propagate merge to related entities per mapping. For a new entity, merge can create a managed copy and insert it later per JPA semantics.

However, **`merge` is not the default fix for every "unsaved transient instance" error**. When the application simply wants to create a new `Customer`, `persist` expresses intent more directly. When only referencing an existing `Customer`, `find`/`getReference` or an appropriate managed reference is usually better than merging a `Customer` from client JSON.

### 11.3. `getReference` for a Target with a Known ID

```java
Customer customerReference =
    em.getReference(Customer.class, customerId);

PurchaseOrder order = new PurchaseOrder(customerReference);
em.persist(order);
```

`getReference` can avoid an immediate SELECT to load the whole `Customer`. However, the provider may return a lazy proxy and **does not always check existence immediately**. If the ID does not exist, errors can occur when accessing the proxy or writing the FK. Validate authorization and handle missing IDs per business requirements.

Do not pass an arbitrary non-existent ID to `getReference` thinking JPA will auto-create a new `Customer`.

## 12. Assigned IDs, Generated IDs, and "Has ID Yet Unsaved"

### 12.1. Generated ID

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

For a new entity:

```java
Customer customer = new Customer("An");
// customer.getId() is usually null right now.
```

Before persist, the new target is unmanaged. Saving the target entity or applying appropriate cascade PERSIST lets JPA create a valid database key.

### 12.2. Assigned ID or Self-Generated UUID

```java
@Entity
public class ApiClient {

    @Id
    private UUID id;

    public ApiClient() {
        this.id = UUID.randomUUID();
    }
}
```

This new entity **already has an ID** right after the constructor yet has not been persisted. If another entity references `ApiClient`, the transient problem still exists:

```java
ApiClient client = new ApiClient(); // Non-null ID.
System.out.println(em.contains(client)); // false.
```

A foreign key with a UUID value will still violate the FK if the target row does not exist and is not INSERTed in the transaction. Do not check "`id != null`" to decide whether a target has definitely been saved.

### 12.3. Knowing an ID Without Knowing Whether Target Exists

An ID coming from an API is just an **input value**. The service needs to verify it represents a valid entity eligible to be linked. Options include:

- `find` to read and verify the target in the persistence context.
- `getReference` when appropriate and permitted to defer verification to FK/access, with clear error handling.
- Query by business key such as `email`/`code` backed by a unique constraint.
- Intentionally create a new entity, `persist` it, and handle duplicate unique key cases.

**Never interpret an arbitrary ID as a managed entity.**

## 13. Unidirectional `@OneToMany`, Join Tables, and Intermediate Constraints

In a **unidirectional** `@OneToMany` relationship, the parent only holds a collection of children:

```java
@Entity
public class Project {

    @Id
    private Long id;

    @OneToMany(cascade = CascadeType.PERSIST)
    @JoinTable(
        name = "project_tasks",
        joinColumns = @JoinColumn(name = "project_id"),
        inverseJoinColumns = @JoinColumn(name = "task_id")
    )
    private List<Task> tasks = new ArrayList<>();
}
```

When both `Project` and `Task` are new, cascade `PERSIST` can help JPA create new Tasks and then write rows in `project_tasks`. You still need schema constraints protecting desired cardinality and FKs.

If replaced with `@JoinColumn(name="project_id")` on the collection, the FK resides on the `Task` table; the provider may use an `INSERT`/`UPDATE` order depending on the mapping. With a `NOT NULL` FK, errors can occur if the provider INSERTs `Task` before populating the FK column and tries to UPDATE afterward.

What to distinguish:

1. **New entity not yet saved:** requires persist/cascade to create the `Task` row.
2. **Association not set properly:** requires mapping the owning side or appropriate join table/FK.
3. **Schema forbids intermediate states:** requires choosing a mapping and write sequence compatible with constraints.

A `NOT NULL` FK error is not always fixed by adding cascade; sometimes cascade is already present, while the **owning side** or SQL sequencing is the real issue. For parent–child relationships routinely needing a non-null FK, a bidirectional model with `@ManyToOne` on the child as the owning side can be more predictable.

## 14. Common Errors and Messages

Exact exception names depend on the JPA provider, operation timing, and framework exception wrapping. Some patterns seen with Hibernate:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| "object references an unsaved transient instance" | Persisting entity references an unpersisted transient target | Which relationship points to a new object; is cascade PERSIST or explicit persist present |
| `TransientPropertyValueException` | Property/association references transient entity in an unsavable situation | Relationship field, nullability, target lifecycle |
| `TransientObjectException` | Provider encountered a transient entity in an operation needing a persistent reference | Object state, operation call, mapping |
| `not-null property references a null or transient value` | Required FK or property lacks a valid value | `@JoinColumn(nullable=false)`, owning side, and schema |
| Database FK violation | Written FK does not point to a valid row | Does target exist and get committed/inserted in the same transaction |
| Duplicate primary/unique key | Persisting new object whose corresponding row already exists | Distinguish new vs. existing; unique constraint; race condition |
| "detached entity passed to persist" | Old object with ID, detached, treated as new | Load managed target or use merge intentionally |
| "multiple representations of same entity" | Graph contains multiple distinct objects representing the same identity | Do not arbitrarily mix duplicate managed/detached instances in same context/merge |
| Error at flush even though persist succeeded | SQL deferred or cascade processed at flush | Inspect full operation sequence and DB constraints |
| Child SQL INSERT missing parent FK | Only modified inverse collection, did not set owning side | Bidirectional sync helper, `line.setOrder(order)` |

Several messages above are **Hibernate-specific**, not a uniform set of exceptions required of every JPA provider. In portable applications, understanding **relationships, lifecycle, and data errors** matters more than catching one specific exception name.

### 14.1. Do Not Treat Symptoms with Indiscriminate Cascade

If you see:

```text
save the transient instance before flushing
```

do not immediately add:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
```

That may make the INSERT work yet creates the risk of deleting `Customer` when `Order` is deleted, or cascading other operations to shared objects. Determine whether the target should be created new or found in the database; only add **the exact needed cascade type** if it reflects business lifecycle boundaries.

### 14.2. Do Not Assume Missing-FK Exceptions Are the Only Failure Mode

An entity can persist successfully yet have unintended relationship state if the mapping is not synchronized on both sides. Example:

```java
order.getLines().add(line);
// Missing line.setOrder(order) on the owning side.
```

With a nullable FK, the order line may exist with `order_id` as null. With a not-null FK, flush can fail. Changing cascade does not fix **failing to set the owning side**.

## 15. What Happens to the Transaction When Flush Fails?

Suppose the flow is:

```java
em.getTransaction().begin();

try {
    em.persist(order);
    em.flush(); // Throws error due to transient association / FK.
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
```

When a persistence operation fails, the transaction may be marked rollback-only or become unsafe to continue. **Do not try to patch the object and continue committing the same failed transaction** as a general recovery pattern.

A safe approach:

1. Log the exception and association details causing the failure.
2. Roll back the failing transaction.
3. Do not reuse a failed persistence context as if nothing happened.
4. Open a valid transaction/context for a fresh attempt per framework conventions.
5. Fix the root cause: persist target, use managed target, fix owning-side mapping, or adjust schema/logic.

After rollback, Java objects may still retain IDs or modified fields in memory even though the database did not commit. Do not rely on ID values on Java objects to conclude a row saved successfully.

### 15.1. `flush` vs. `commit`

- `persist`: brings a new entity under management per JPA semantics.
- `flush`: requests synchronizing pending operations to the database within the transaction.
- `commit`: completes the transaction and confirms changes if successful.

A transient association can be detected at any of these steps depending on the provider. `flush` is useful in **test environments** to surface errors earlier, yet it is not a mechanism that automatically fixes relationships.

### 15.2. Do Not Rely on Accidental SQL Ordering

Calling `em.flush()` after every `persist` can slow down flows unnecessarily. With valid mappings and properly managed graphs, the ORM can usually plan operation ordering by dependencies.

However, if the schema forbids intermediate states that the current mapping cannot satisfy (such as a `NOT NULL` FK in a unidirectional `OneToMany` written in multiple steps), **change the mapping or write workflow** rather than scattering `flush` across services.

## 16. Handling Creation in Spring Data JPA

### 16.1. `save()` Does Not Automatically Rescue Every Transient Association

In Spring Data JPA, repositories provide `save(entity)`. Depending on the entity's newness state and ID/version detection mechanisms, saving is typically carried out via `persist` or `merge`.

However:

```java
PurchaseOrder order = new PurchaseOrder(new Customer("Mai"));

orderRepository.save(order);
```

does not mean the framework will definitely create the new `Customer`. It still relies on **JPA mappings and cascades**, along with entity state and the specific execution path.

Nor should `@Transactional` be treated as an auto-persist switch for the entire object graph. Transactions define the unit-of-work boundary; they **do not replace cascade policies or explicit target persistence**.

### 16.2. Service Separating Two Use Cases: New Customer vs. Existing Customer

**Use case A — create a new customer along with an order:**

```java
@Service
public class PurchaseOrderService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createWithNewCustomer(String customerName) {
        Customer customer = new Customer(customerName);
        em.persist(customer);

        PurchaseOrder order = new PurchaseOrder(customer);
        em.persist(order);

        // With IDENTITY, the provider may need to INSERT to know the ID;
        // the ID value is used per generator lifecycle.
        em.flush();
        return order.getId();
    }
}
```

This example uses Spring `@Service`, `@Transactional`, and `jakarta.persistence.PersistenceContext`; real applications require appropriate imports and data constraints.

**Use case B — create an order for an existing customer:**

```java
@Transactional
public Long createForExistingCustomer(Long customerId) {
    Customer customer = em.find(Customer.class, customerId);

    if (customer == null) {
        throw new IllegalArgumentException("Customer does not exist");
    }

    PurchaseOrder order = new PurchaseOrder(customer);
    em.persist(order);
    em.flush();
    return order.getId();
}
```

The two paths show clearly: **creating new** and **referencing existing data** are not the same operation. This prevents APIs from accidentally creating duplicate customers because a client sent an unmanaged object.

### 16.3. DTOs/Commands Avoid Ambiguous-State Graphs

Instead of receiving a whole entity graph from an HTTP request:

```json
{
  "customer": {
    "id": 10,
    "fullName": "Mai"
  },
  "lines": [
    {"sku": "MOUSE", "quantity": 2}
  ]
}
```

use an explicit command:

```json
{
  "customerId": 10,
  "lines": [
    {"sku": "MOUSE", "quantity": 2}
  ]
}
```

The service will:

1. Check permissions for customer ID 10.
2. Load the existing managed `Customer`.
3. Create a new `PurchaseOrder`.
4. Create new transient `OrderLine` instances belonging to `Order`.
5. Persist `Order` and cascade PERSIST to lines per appropriate mapping.

This design avoids deserializing a detached or transient `Customer` and asking JPA to guess "create new or reference existing row".

## 17. Database Constraints and Consistency

### 17.1. `@JoinColumn(nullable=false)` Is Not the Entire Protection

```java
@ManyToOne(optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

JPA metadata expresses a required association, yet the database should still have:

```sql
customer_id BIGINT NOT NULL
    REFERENCES customers(id)
```

**NOT NULL** ensures the FK is not empty. **FOREIGN KEY** ensures the FK value points to a valid row. Both have distinct responsibilities, and neither annotation automatically turns a transient entity into a saved target.

### 17.2. Bean Validation vs. Persistence Cascade

You may encounter:

```java
@NotNull
@Valid
@ManyToOne(optional = false)
private Customer customer;
```

`@NotNull` and `@Valid` belong to Bean Validation, not equivalents to JPA's `cascade=CascadeType.PERSIST`.

- `@NotNull` verifies the reference is non-null during validation.
- `@Valid` can request recursive validation into the related object.
- `cascade=PERSIST` decides whether to propagate JPA save operations.

A transient `Customer` can pass name/email validation while **still not yet persisted**. Valid validation does not guarantee a valid foreign key.

### 17.3. Unique Constraints and Race Conditions

If two transactions concurrently create a `Customer` with the same email, both may check "not yet present" before inserting. Java-only checks do not solve concurrency. Place a unique constraint on the natural key that must be unique and handle duplicate-creation errors at the domain level.

```sql
ALTER TABLE customers
ADD COLUMN email VARCHAR(255);

CREATE UNIQUE INDEX uq_customers_email
    ON customers(email);
```

If you want to reuse an existing `Customer`, define an appropriate business key and a race-safe lookup/create workflow, rather than adding cascade PERSIST whenever encountering a transient exception.

## 18. When Should You Change the Design Instead of Auto-Persisting?

Some "unsaved" objects indicate an unclear data model.

### 18.1. Is the Child Object Truly an Independent Entity?

If an `Address` only holds street/city/zip and belongs entirely to `Customer`, consider `@Embeddable` instead of `@OneToOne` or `@ManyToOne`:

```java
@Embeddable
public class Address {
    private String street;
    private String city;
    private String zipCode;
}

@Entity
public class Customer {
    @Id
    private Long id;

    @Embedded
    private Address address;
}
```

`Address` here is an **embedded value object**, not a separate entity. When creating `Customer`, there is no need to `persist(address)` because JPA stores `Address` fields as part of the `Customer` row.

Not every separate Java class needs to be an `@Entity` with an ID and cascades.

### 18.2. Reference by Business Key Instead of a New Entity

If `Order` references an existing country in a `countries` table, an API sending `countryCode="VN"` does not mean you should construct `new Country("VN")` and cascade persist. Look up `Country` by code or reference the existing entity properly; a unique constraint on `countries` protects uniqueness.

### 18.3. Associations with Their Own Metadata

If `Order` and `Product` link with quantity/unit price/status, a direct `@ManyToMany` is insufficient. Create an intermediate `OrderItem` entity with two `@ManyToOne` associations. When a new `Order` has a new `Item`:

- `OrderItem` can be persisted via cascade from `Order`.
- `Product` is normally a shared entity, looked up as managed by ID.
- Do not cascade REMOVE from `OrderItem` to `Product`.

The right model makes persist flows clearer and prevents transient `Product` records from being accidentally created from client data.

### 18.4. Entities Created in Separate Systems

If the target is created in another service and only an external ID exists, JPA cannot cascade across microservice boundaries to "persist" an entity in an external database. Store a reference/foreign ID per integration design, validate existence via API/events if needed, and handle eventual consistency. `CascadeType.PERSIST` only pertains to the **current persistence context/JPA mapping**, not distributed transactions or remote object creation.

## 19. A Reasoning Process When Encountering a Transient Association

When encountering an "unsaved transient instance" message or flush failure due to linking a new entity, follow these steps:

1. **Identify the relationship field** named in the error, such as `PurchaseOrder.customer` or `OrderLine.order`.
2. **Determine the target instance's state**: new, managed, detached, or removed; do not judge solely by whether ID is null.
3. **Determine business intent:** do you want to create a new target, or must you use an existing entity?
4. **Determine lifecycle ownership:** is the target an exclusive child, a shared entity, or a value object?
5. **Choose the creation operation:** call `persist(target)` explicitly or specify `cascade=PERSIST` on the appropriate association.
6. **Check the owning side:** which field controls the FK? With `mappedBy`, set the owning side, not just the inverse collection.
7. **Check IDs:** generated/assigned/derived identity, ID assignment timing, and the provider's ability to order INSERTs.
8. **Check schema:** FK, NOT NULL, UNIQUE, JOIN TABLE, and existing data.
9. **Check transaction:** are all operations inside the same valid transaction/persistence context?
10. **Handle errors and roll back:** do not keep committing a failed transaction; fix logic and retry in an appropriate context.
11. **If from an API:** avoid merging/persisting raw ambiguous object graphs; use DTOs/commands and load managed targets.
12. **If the error recurs:** inspect actual SQL to distinguish missing persist, unset owning side, or constraint/ordering issues.

### Quick Decision Table

| Scenario | Initial Approach | Avoid |
|---|---|---|
| New Order references a validly newly created Customer | `persist(customer)` then `persist(order)` in same transaction | Adding `cascade=ALL` to ManyToOne just to clear errors |
| New Order references an existing Customer by ID | `find`/managed reference for Customer, then persist Order | Creating a fake transient Customer and persisting |
| New Order has owned new OrderLines | `@OneToMany(cascade=PERSIST)` and helper setting owning side | Adding lines only to inverse list |
| Managed Order gets a new line added | Explicit `persist(line)` or properly designed cascade | Assuming `list.add` immediately saves the line |
| New Article has a new Tag, yet Tag is shared | Persist or resolve Tag separately before linking | `CascadeType.REMOVE`/`ALL` on ManyToMany |
| Entity from another context with same ID | Load managed target or merge intentionally | `persist(detached)` as a new entity |
| Target has assigned UUID yet unpersisted | Persist target or appropriate cascade PERSIST | Assuming non-null ID proves row exists |
| Target is merely a dependent value object | Consider `@Embeddable` | Creating unnecessary entity and complex cascades |
| Required FK and child INSERT lacks parent | Set owning side, mapping, and write order properly | Dropping NOT NULL unconditionally in production |

## 20. Common Conceptual Mistakes

| Claim | Correct Understanding |
|---|---|
| "Having a Java reference makes the ORM auto-save the target object." | Only saved when target is explicitly persisted or persistence operation is properly cascaded. |
| "`@ManyToOne` automatically cascades PERSIST." | By default it does not propagate persist unless configured with corresponding cascade. |
| "`cascade=ALL` fixes every transient error." | ALL includes REMOVE and other operations, risking loss of shared entities. |
| "`@OneToMany(mappedBy=...)` is enough to set the FK." | You must update the owning side, typically `@ManyToOne` on the child. |
| "Having a non-null ID guarantees it is saved." | Assigned IDs/UUIDs can exist on transient objects; detached objects also have IDs. |
| "If `em.contains(entity)==false`, just `persist(entity)`." | False also covers detached, removed, and objects from other contexts. |
| "No transaction needed once cascade is enabled." | Cascade does not replace transactions and rollbacks. |
| "`em.persist(parent)` returning normally means the whole graph is valid." | Errors may only surface at flush/commit. |
| "`@Valid` is also persistence cascade." | Bean Validation cascade and JPA cascade are two separate mechanisms. |
| "`merge` turns the detached input object into managed." | The managed object is the return value; input remains detached. |
| "`getReference` guarantees the target row really exists." | A proxy may not check existence; FK/lazy access can fail later. |
| "Removing a child from the list makes the ORM delete an unsaved child." | Orphan removal has state limits and is not how new entities are generally managed. |
| "If FK errors, just make it nullable." | Check domain invariants, owning side, SQL sequencing, and transactions. |
| "Use the same cascade for every relationship." | Lifecycle ownership of OrderLine differs from Customer, Tag, Department. |

## 21. Practice Exercises

### Exercise 1 — Intentionally Reproduce a Transient Error on ManyToOne

Create `Customer` and `PurchaseOrder` as in section 3, with `purchase_orders.customer_id NOT NULL` FK. In a transaction:

```java
Customer customer = new Customer("Mai");
PurchaseOrder order = new PurchaseOrder(customer);

em.persist(order);
em.flush();
```

Observe the timing and provider error type. Explain why JPA does not automatically create `Customer`.

### Exercise 2 — Fix with Explicit Persist

Re-run the scenario above, adding:

```java
em.persist(customer);
em.persist(order);
```

within the same transaction. Verify data after commit: both `Customer` and `Order` must exist, with the FK pointing to the right ID. Compare the number of SQL statements emitted and when the ID appears.

### Exercise 3 — Creating OrderLine via Cascade

Create a new `PurchaseOrder` and two new `OrderLine`s, declaring `cascade=PERSIST` on `Order.lines` and `mappedBy="order"`. Use helper `order.addLine(line)` to sync both sides and call `em.persist(order)`.

Compare three outcomes:

1. Cascade enabled and owning side set.
2. Cascade enabled without setting `line.order`.
3. Owning side set without cascade and without persisting lines.

Explain the three distinct roles of cascade, owning side, and database FK.

### Exercise 4 — Adding a Child to a Managed Parent

Load an existing `Order` by ID using `em.find`; create a transient `OrderLine`, add it to the collection, and observe `em.contains(newLine)` before/after `em.persist(newLine)` and after flush.

Try the approach relying on cascade PERSIST per your provider's mapping. Explain why a Java `list.add` call is not a persist command.

### Exercise 5 — Existing Target vs. Detached Target

Load `Customer` with `em1`, close the context, and keep the detached object. In `em2`, compare:

- Getting managed `Customer` via `em2.find(Customer.class, detached.getId())`.
- Calling `em2.merge(detached)` and using **the return value**.
- Calling `em2.persist(detached)` as if it were a new object.

Observe state differences and exception handling in your test environment. Do not treat the three approaches as equivalent.

### Exercise 6 — Shared Tag and ManyToMany

Create two `Article`s referencing the same `Tag` `"jpa"`. Persist `Tag` once and attach the managed instance to both `Article`s. Place a unique constraint on `tag.code`.

Explain why `cascade=REMOVE` should not be enabled from `Article` to `Tag`; deleting an `Article` must not delete a `Tag` still used by other `Article`s.

### Exercise 7 — Assigned UUID Is Still Transient

Create an `ApiClient` whose UUID is assigned in the constructor yet not persisted. Have another entity point to that `ApiClient` via an association. Check `id != null`, `em.contains(client)`, and the effect at flush if `client` is not persisted.

Explain why an existing ID in Java does not guarantee a valid foreign key.

### Exercise 8 — Comparing FK Errors with Missing Cascade Errors

Create two experiments:

- An `Order` pointing to a transient `Customer`, without cascade PERSIST.
- A persisted `Order`, where the inverse `OrderLine` collection receives a child without setting `line.order`.

Observe the errors and SQL. Identify which error comes from **unpersisted target** and which comes from **unset owning side**. Both can cause FK constraints to fail, yet the fixes differ.

### Exercise 9 — API Command

Design an endpoint creating an `Order` with a payload containing only `customerId` and a list of `sku/quantity` items. Describe the service:

1. Validate permissions and input data.
2. Load managed `Customer`.
3. Create new `Order`.
4. Create new `OrderLine`s via helper.
5. Persist `Order` and cascade PERSIST to lines.
6. Commit and return ID.

Why does using an ID instead of deserializing an entire `Customer` from the client make the entity lifecycle clearer?

## 22. Core Takeaways

**A new entity assigned to a relationship field remains transient until JPA receives an appropriate persist operation.** To save a valid relationship, you must **create/fetch the target entity in the right lifecycle**, while also **setting the owning side of the relationship** so the foreign key or join table is written accurately.

The two primary approaches are **explicit `em.persist(target)`** when the service intentionally creates the target entity, or **`cascade=CascadeType.PERSIST`** when the target entity genuinely depends on the source entity's lifecycle. For shared entities such as Customer, Department, Product, or Tag, usually look up the existing target or persist it in its own use case, rather than enabling `CascadeType.ALL` indiscriminately.

Clearly distinguish **new** from **detached**, **managed state** from **database existence**, **cascade** from **owning side**, and **flush** from **commit**. When encountering a transient reference error, do not merely tweak annotations: trace business intent, each object's state, FK structure, and transaction boundaries to choose a consistent persistence strategy and avoid creating duplicates or deleting data by mistake.
