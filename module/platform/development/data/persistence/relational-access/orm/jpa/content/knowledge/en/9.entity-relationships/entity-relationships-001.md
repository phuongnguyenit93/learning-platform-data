# Translating Business Relationships into JPA Entity Associations

A domain model often starts with statements such as: **"A customer has many orders"**, **"Each order consists of many order lines"**, **"A product can appear in many orders"**. From these statements, developers must determine which objects are entities, what the relationship *cardinality* is, which table should hold the foreign key, and which Java Persistence API (JPA) association is appropriate.

Crucially, **a business relationship does not automatically map to a single JPA annotation**. The same "has many" description can be implemented with `@OneToMany`, `@ManyToMany`, an intermediate entity, or just a query by foreign key. The right choice depends on business rules, data lifecycle, and how the system needs to query and update data.

This lesson walks through **business language → entity model → data relationship → JPA annotations → transactional operations**, using a consistent example of customers, orders, order lines, and products.

## 1. Start from the Business Story, Not from Annotations

Suppose a sales system has the following requirements:

1. A **Customer** can create many **PurchaseOrder**s.
2. Each **PurchaseOrder** must belong to exactly one **Customer**.
3. A **PurchaseOrder** consists of at least one **OrderLine** when the order is confirmed.
4. Each **OrderLine** references exactly one **Product** and has a quantity and unit price at the time of ordering.
5. A **Product** can be referenced by many **OrderLine**s.
6. When removing a line item from an order being edited, that line no longer exists independently.
7. Do not delete product history just because an order is deleted.

From these statements, do not rush into writing `@OneToMany` or `@ManyToMany`. First, determine:

- **Which entities have their own identity and lifecycle?**
- **Cardinality on each side:** one, many, optional (zero), or mandatory?
- **Which navigation directions are actually needed in code?**
- **Which row owns the foreign key or join table?**
- **Does the child entity depend on the parent entity's lifecycle?**
- **Is there business data attached to the relationship itself?**
- **Is deleting or changing the link allowed, and within which transaction is it performed?**

Example initial answers:

| Business relationship | Data nature | Typically appropriate mapping |
|---|---|---|
| Customer creates PurchaseOrder | One customer has 0..n orders; each order belongs to 1 customer | `PurchaseOrder → Customer` via `@ManyToOne` |
| PurchaseOrder consists of OrderLine | An order has 0..n lines during drafting; a line belongs to 1 order | `@OneToMany` + `@ManyToOne`, consider `orphanRemoval` |
| OrderLine refers to Product | Many lines can reference one product | `@ManyToOne` from OrderLine to Product |
| OrderLine has quantity and unitPrice | Data belongs to the order line itself | `OrderLine` is a separate entity instead of a bare Many-to-Many relationship |
| Customer has a shipping address | Can be snapshot data attached to the order | `@Embeddable` or a separate entity depending on needs |
| Employee is assigned multiple roles | Many-to-many if the link has no own data | `@ManyToMany` or an assignment entity if it has metadata |

Design decisions must be based on those questions, not merely on plural nouns in Java property names.

## 2. Distinguishing Entities, Value Objects, and Simple Attributes

Before mapping relationships, determine whether an object should be an entity.

### 2.1. Entities Have Persistent Identity

`Customer`, `PurchaseOrder`, and `Product` typically have primary keys, lifecycles, update rules, and are referenced independently. They are suited to be declared as `@Entity`.

Example:

~~~java
@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @Column(name = "name", nullable = false, length = 200)
    private String name;

    protected Product() {}

    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
~~~

`Product` has its own identity. The fact that an order references a product does not mean the order owns the lifecycle of that product.

### 2.2. Value Objects Are Often Embedded

For example, a shipping address is a *snapshot* of the information the customer entered when placing the order:

~~~java
@Embeddable
public class ShippingAddress {

    @Column(name = "ship_street", nullable = false)
    private String street;

    @Column(name = "ship_city", nullable = false)
    private String city;

    protected ShippingAddress() {}

    public ShippingAddress(String street, String city) {
        this.street = street;
        this.city = city;
    }
}
~~~

Inside the order entity:

~~~java
@Embedded
private ShippingAddress shippingAddress;
~~~

If an address is just a group of attributes without independent identity, `@Embedded` is usually clearer than creating an `Address` entity and adding an unnecessary `@ManyToOne` relationship. Conversely, if the business manages an **address book** with IDs, sharing permissions, and its own lifecycle, `Address` can be an entity.

**Rule:** Having two objects appear in a domain diagram is not enough to conclude they must be linked by a foreign key. Check whether they have separate identities or one object is merely a value of another.

## 3. From Business Description to Cardinality

*Cardinality* describes how many instances on one side can be linked to the other side.

| Description | Typical cardinality | Candidate JPA relationship |
|---|---|---|
| An account has at most one profile | 1 ↔ 0..1 or 1 ↔ 1 | `@OneToOne` |
| A customer has many orders | 1 ↔ 0..n | `@ManyToOne` / `@OneToMany` |
| An order has many order lines | 1 ↔ 1..n at the ordering rule level | `@OneToMany` / `@ManyToOne` |
| Each order line references one product | n ↔ 1 | `@ManyToOne` |
| Each student takes many courses, each course has many students | n ↔ n | `@ManyToMany` or a join entity |
| An employee may not have a manager yet | n ↔ 0..1, self-referencing | `@ManyToOne` to the same entity type |

**Cardinality is not synonymous with optionality.** For instance, a customer having 0 orders is valid, whereas each order must have exactly 1 customer. On the `PurchaseOrder.customer` side, the property must not be `null`; on the `Customer` order list side, an empty list is completely normal.

At the same time, the requirement "an order must have at least one line when confirmed" usually needs to be checked at the **service/domain** layer; simply using `@OneToMany` does not automatically create an "at least one element" constraint in the DB.

## 4. Many-to-One Relationship: Each Order Belongs to One Customer

This is the core association for representing "many orders belong to the same customer".

### 4.1. Data Diagram

~~~text
customer                       purchase_order
-----------------------        ---------------------------
id (PK)  <-------------------- customer_id (FK, NOT NULL)
email                           id (PK)
name                            order_status
                                created_at

1 Customer  <----------  N PurchaseOrder
~~~

The foreign key `purchase_order.customer_id` points to `customer.id`. Because the foreign key is stored in the order table, the relationship from `PurchaseOrder` to `Customer` is the convenient side to configure and update.

### 4.2. Customer Entity

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email", nullable = false, unique = true, length = 254)
    private String email;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    protected Customer() {}

    public Customer(String email, String fullName) {
        this.email = email;
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }
}
~~~

There is no need to declare `List<PurchaseOrder>` on `Customer` yet. If the business logic only needs to access the customer from an order, a **unidirectional relationship** from `PurchaseOrder` to `Customer` is sufficient.

### 4.3. PurchaseOrder Entity

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}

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
~~~

Meaning:

- `@ManyToOne`: many orders can reference the same `Customer`.
- `@JoinColumn(name = "customer_id")`: the foreign key column resides in the `purchase_order` table.
- `optional = false`: the entity association is required to exist according to JPA metadata.
- `nullable = false`: the foreign key column is described as disallowing `NULL` during schema generation.
- `fetch = LAZY`: hints to the provider to load the customer only when actually needed. Deferring to-one loading also depends on implementation/provider capabilities.
- Do not place `cascade = CascadeType.REMOVE` on customer: deleting an order should not delete a customer who may have other orders.

Mapping configuration supports constraints; the **actual foreign key in the DB** directly protects referential integrity when there are multiple data write paths.

### 4.4. Corresponding SQL

PostgreSQL example:

~~~sql
CREATE TABLE customer (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(254) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer(id)
);
~~~

`@JoinColumn` tells JPA how to link; the `FOREIGN KEY` and `NOT NULL` constraints in the DB ensure data cannot reference a non-existent customer key according to DB rules.

## 5. Should You Add the Reverse Direction on Customer?

If a screen needs to iterate through a customer's orders, you can add:

~~~java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders = new ArrayList<>();
~~~

In `Customer`:

~~~java
public List<PurchaseOrder> getOrders() {
    return Collections.unmodifiableList(orders);
}
~~~

Here, `mappedBy = "customer"` is the **Java property name** `customer` in the `PurchaseOrder` entity. It is not the table name `customer` or the column name `customer_id`.

### 5.1. The Owning Side of the Relationship

In a bidirectional relationship:

~~~text
Customer.orders
    @OneToMany(mappedBy = "customer")
         |
         | inverse side
         v
PurchaseOrder.customer
    @ManyToOne
    @JoinColumn(name = "customer_id")
         |
         | owning side
         v
purchase_order.customer_id
~~~

`PurchaseOrder.customer` is the **owning side** in this mapping because it controls the foreign key column. `Customer.orders` is the *inverse side*, allowing traversal in the reverse direction.

**Adding an order to `customer.orders` without updating `order.customer` is not enough for JPA to persist the FK properly.** With bidirectional associations, application code is responsible for keeping both sides consistent in memory.

### 5.2. Helpers to Maintain Both Sides

A design can provide domain methods to assign a customer to an order instead of exposing setters and lists for any caller to mutate:

~~~java
// In Customer (example addition for the bidirectional entity version)
void registerOrder(PurchaseOrder order) {
    if (!orders.contains(order)) {
        orders.add(order);
    }
}

void unregisterOrder(PurchaseOrder order) {
    orders.remove(order);
}

// In PurchaseOrder
public void assignCustomer(Customer newCustomer) {
    if (newCustomer == null) {
        throw new IllegalArgumentException("Customer is required");
    }
    if (this.customer == newCustomer) {
        return;
    }

    Customer oldCustomer = this.customer;
    this.customer = newCustomer; // owning side
    if (oldCustomer != null) {
        oldCustomer.unregisterOrder(this);
    }
    newCustomer.registerOrder(this);
}
~~~

This snippet illustrates how to synchronize both sides, assuming the class declares `Customer.orders` and package-private helpers are accessible in the same package. If business rules do not allow changing the order owner, the constructor can assign the customer once and the system does not need to provide an `assignCustomer` method.

Keeping a relationship unidirectional is usually simpler and less risky if no use case requires traversing the reverse direction. When a screen needs a customer's list of orders, a repository query by `customer.id` can also be a good choice without expanding the entity with a collection.

## 6. One-to-Many Relationship: PurchaseOrder Owns Order Lines

An order consists of order lines; each line has a quantity and unit price at the time of ordering. This is a classic case of a child's lifecycle depending on its parent.

### 6.1. Why Should OrderLine Be an Entity?

A many-to-many relationship `PurchaseOrder ↔ Product` only says an order contains products, but fails to model:

- The quantity of each product in the order.
- The unit price at the time of purchase (which differs from Product's current price).
- Promotions, notes, or taxes per line.
- Rules for editing/deleting individual lines.
- The ability for the same product to appear in multiple lines for different purposes.

Because each line has its own data and lifecycle, creating an `OrderLine` entity is a more expressive model than a direct `@ManyToMany` between `PurchaseOrder` and `Product`.

Diagram:

~~~text
purchase_order 1 ---- N order_line N ---- 1 product

order_line:
    id (PK)
    order_id (FK)
    product_id (FK)
    quantity
    unit_price_at_order
~~~

### 6.2. OrderLine Entity

~~~java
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

@Entity
@Table(name = "order_line")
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

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(
        name = "unit_price_at_order",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal unitPriceAtOrder;

    protected OrderLine() {}

    OrderLine(
        PurchaseOrder order,
        Product product,
        int quantity,
        BigDecimal unitPriceAtOrder
    ) {
        if (order == null || product == null || unitPriceAtOrder == null) {
            throw new IllegalArgumentException("Required order line data");
        }
        if (quantity <= 0 || unitPriceAtOrder.signum() < 0) {
            throw new IllegalArgumentException("Invalid quantity or price");
        }
        this.order = order;
        this.product = product;
        this.quantity = quantity;
        this.unitPriceAtOrder = unitPriceAtOrder;
    }

    void detachFromOrder() {
        this.order = null;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public BigDecimal getLineTotal() {
        return unitPriceAtOrder.multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

The code assumes `PurchaseOrder` and `OrderLine` have package-private access to each other when in the same package.

`OrderLine.product` **is only a reference to Product**. There is no reason to delete Product when deleting an OrderLine; nor should `PERSIST` be indiscriminately cascaded to Product if products must be created in a separate workflow.

### 6.3. Adding the Collection in PurchaseOrder

~~~java
import jakarta.persistence.CascadeType;
import jakarta.persistence.OneToMany;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();

public List<OrderLine> getLines() {
    return Collections.unmodifiableList(lines);
}

public void addLine(
    Product product,
    int quantity,
    BigDecimal unitPrice
) {
    OrderLine line = new OrderLine(this, product, quantity, unitPrice);
    lines.add(line);
}

public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.detachFromOrder();
    }
}
~~~

Meaning:

- `mappedBy = "order"` points to the field `OrderLine.order`, which is the owning side of the FK.
- `cascade = ALL` forwards persistence operations from the order to its order lines. This is appropriate **when the order line's lifecycle belongs to the order**.
- `orphanRemoval = true` marks a line item detached from its containing relationship for deletion according to JPA semantics, suitable when a line has no meaning outside an order.
- The `addLine` helper creates a line with `order = this` to keep both sides synchronized.
- The `removeLine` helper removes the line from the collection and updates the `order` field in memory.

Do not directly replace `lines` with another list when adding or removing individual lines; for managed entities with `orphanRemoval`, keeping the JPA-managed collection and mutating it through helpers is generally safer.

### 6.4. Corresponding Schema

~~~sql
CREATE TABLE product (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_at_order DECIMAL(14, 2) NOT NULL,

    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_order(id),
    CONSTRAINT fk_line_product
        FOREIGN KEY (product_id) REFERENCES product(id),
    CONSTRAINT ck_line_quantity CHECK (quantity > 0),
    CONSTRAINT ck_line_price CHECK (unit_price_at_order >= 0)
);
~~~

`OrderLine` is an entity even though it depends on the order in the domain. Having its own identity makes updating, deleting, and retrieving individual lines exact; a composite key can be chosen when the model truly needs one, though that is a different decision from cardinality.

### 6.5. Minimum One Order Line Rule

`@OneToMany` allows an empty collection. If an order can only be confirmed when it has at least one line, check this in the business operation:

~~~java
public void confirm() {
    if (lines.isEmpty()) {
        throw new IllegalStateException(
            "Cannot confirm an order without lines"
        );
    }

    this.status = OrderStatus.CONFIRMED;
}
~~~

`OrderStatus` and the `status` field are optional additions depending on the model. The "at least one line" rule does not automatically emerge just because the collection is `@OneToMany`.

**Domain takeaway:** mapping specifies how records are joined; the domain/service specifies **when a combination of data is valid**.

## 7. Distinguishing Owning Side from Navigation Direction

Two questions are very easy to confuse:

1. **From which class can code navigate to which class?** → Navigation direction (unidirectional/bidirectional).
2. **Which field modifies the relationship in the database?** → The owning side of the association.

Example:

~~~java
// PurchaseOrder
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;

// Customer
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
~~~

Code can navigate in **both directions**; yet the FK still resides on the `purchase_order` table, with `PurchaseOrder.customer` as the owning side.

| Term | Meaning | How to identify |
|---|---|---|
| Unidirectional | Only one side has a property referencing the other | One relationship field |
| Bidirectional | Both sides declare properties reflecting the relationship | Two fields with matching mappings |
| Owning side | The side JPA uses to control the link when writing to the DB | In bidirectional Many-to-One/One-to-Many, usually the `@ManyToOne` side |
| Inverse side | The side declaring `mappedBy` | Does not independently determine the FK |
| `@JoinColumn` | Foreign key column linking to the target record | Placed on the side appropriate for the mapping |
| `mappedBy` | Java field/property name on the owning side | Not the SQL column name |

Do not set `mappedBy = "customer_id"` when the field on the other side is `customer`; the correct setting is `mappedBy = "customer"`.

### 7.1. Unidirectional One-to-Many Without mappedBy

JPA also supports a `@OneToMany` without a corresponding `@ManyToOne` direction. Depending on configuration, the provider may use a default join table; adding `@JoinColumn` may use an FK on the child table according to supported mappings.

If the database has FK `order_line.order_id` and the domain also needs to know the parent order from `OrderLine`, a bidirectional relationship with `mappedBy` is usually clear. Do not add a second direction solely to satisfy a formal convention when the code does not need it.

## 8. `@OneToOne`: When Each Side Has at Most One Object

A requirement: "Each account has at most one personal profile, and each profile belongs to exactly one account."

Database diagram:

~~~text
account                          account_profile
------------------------         -------------------------------
id (PK)  <---------------------  account_id (FK, UNIQUE, NOT NULL)
email                            id (PK)
                                 bio
~~~

Placing **UNIQUE** on `account_profile.account_id` enforces "one account has at most one profile" in the database.

Profile entity:

~~~java
@Entity
@Table(name = "account_profile")
public class AccountProfile {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "account_id",
        nullable = false,
        unique = true
    )
    private Account account;

    @Column(name = "bio")
    private String bio;

    protected AccountProfile() {}

    public AccountProfile(Account account, String bio) {
        this.account = account;
        this.bio = bio;
    }
}
~~~

If navigation from account to profile is needed, you can add to `Account`:

~~~java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountProfile profile;
~~~

`mappedBy = "account"` points to the Java field `AccountProfile.account`. The `AccountProfile` side holds the FK and is the owning side. In JPA, `@OneToOne` defaults to `EAGER` fetch; specifying `LAZY` is a request/option whose provider support should be verified, especially on the inverse side.

### 8.1. Shared Primary Key Structure

If the profile's lifecycle is completely tied to the account, another approach is to use `@MapsId` so `AccountProfile` shares its primary key with `Account`:

~~~java
@Entity
public class AccountProfile {

    @Id
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id")
    private Account account;

    protected AccountProfile() {}
}
~~~

In this approach, `account_profile.account_id` serves as both the primary key and the FK to `account.id`. This mapping fits identity-dependent one-to-one relationships; it is not necessary for every One-to-One case.

### 8.2. Must One-to-One Have Two Fields?

No. Many cases only need `AccountProfile.account`. If the profile screen is always looked up by account ID, a repository query can handle it as well. Choose navigation directions based on use cases and avoid creating overly wide object graphs.

## 9. `@ManyToMany`: When a Link Has No Own Business Data

Scenario of students taking courses:

- A student takes many courses.
- A course has many students.
- Initially, you only need to know "enrolled" without extra per-enrollment attributes.

A join table `student_course` can be used:

~~~text
student 1 -- N student_course N -- 1 course

student_course:
    student_id (FK)
    course_id  (FK)
    PRIMARY KEY (student_id, course_id)
~~~

Simple mapping:

~~~java
@Entity
public class Student {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_course",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();
}
~~~

Reverse side, if needed:

~~~java
@Entity
public class Course {

    @Id
    private Long id;

    @ManyToMany(mappedBy = "courses")
    private Set<Student> students = new HashSet<>();
}
~~~

`Student.courses` is the owning side of the join table in this example. With a bidirectional relationship, keep both collections synchronized via helpers when updating in memory.

**Do not configure `CascadeType.REMOVE` by default on Many-to-Many between independent entities.** Deleting a student must not cascade-delete a course that many other students are taking.

### 9.1. When the Relationship Has Attributes: Use an Intermediate Entity

Additional business rule: "Each student enrollment has an enrollment timestamp, status, and final grade."

At this point, the relationship becomes its own domain concept: `Enrollment`.

~~~text
Student 1 ---- N Enrollment N ---- 1 Course
                       |
                       +-- enrolledAt
                       +-- status
                       +-- finalGrade
~~~

Definition:

~~~java
@Entity
@Table(
    name = "enrollment",
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"student_id", "course_id"}
    )
)
public class Enrollment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "student_id", nullable = false)
    private Student student;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "course_id", nullable = false)
    private Course course;

    @Column(name = "enrolled_at", nullable = false)
    private Instant enrolledAt;

    protected Enrollment() {}

    public Enrollment(Student student, Course course, Instant enrolledAt) {
        this.student = student;
        this.course = course;
        this.enrolledAt = enrolledAt;
    }
}
~~~

`Instant` comes from `java.time.Instant`. Each enrollment has its own identity and data; the foreign keys along with the UNIQUE constraint ensure at most one row per student-course pair under this rule.

If business rules allow retaking the same course across multiple terms, UNIQUE on `(student_id, course_id)` will no longer fit; `term_id` can be added or the model adjusted. This is a clear example of **business rules determining database constraints**, while annotations merely express that decision.

## 10. Self-Referencing Relationships: Employee Management Hierarchy

In an org chart:

- An employee may have a manager or none.
- A manager may have many direct reports.

An entity references itself:

~~~java
@Entity
@Table(name = "employee")
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "manager_id")
    private Employee manager;

    @OneToMany(mappedBy = "manager")
    private List<Employee> directReports = new ArrayList<>();
}
~~~

SQL:

~~~sql
CREATE TABLE employee (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    manager_id BIGINT NULL,
    CONSTRAINT fk_employee_manager
        FOREIGN KEY (manager_id) REFERENCES employee(id)
);
~~~

`manager_id` is nullable because top-level employees may have no manager. Mapping does not automatically prevent cycles such as A managing B and B managing A, or someone managing themselves. If the system forbids cycles, validation/domain logic and corresponding concurrency handling rules are needed.

Do not configure cascade REMOVE on `Employee.manager`: deleting an employee does not mean deleting all upper-level managers.

## 11. Optionality, Uniqueness, and Physical Constraints

JPA relationships describe object structure; SQL constraints enforce integrity even when multiple applications write to the DB.

| Business rule | Common JPA mapping | Corresponding DB constraint |
|---|---|---|
| Every order must have a customer | `@ManyToOne(optional = false)` | `customer_id NOT NULL` and `FOREIGN KEY` |
| Every profile belongs to an account | `@OneToOne(optional = false)` | FK `NOT NULL` |
| Each account has at most one profile | `@OneToOne` + `unique = true` on FK | `UNIQUE(account_id)` |
| An order may have no lines while in draft | `@OneToMany` collection can be empty | Usually no FK constraint automatically enforces min-count |
| Do not record duplicate enrollments for a term | Intermediate entity + unique constraint | `UNIQUE(student_id, course_id, term_id)` if appropriate |
| OrderLine.quantity must be greater than 0 | Domain/Bean Validation check | `CHECK(quantity > 0)` |
| Deleting a customer requires a policy for orders | Cascade/restrict per business rules | FK `ON DELETE` in schema, or explicit service logic |

`optional = false` and `nullable = false` address related layers but do not completely replace each other. `optional` is JPA association metadata; `nullable` describes the column. DB constraints must actually be created and maintained via migrations/DDL.

For the rule "every order has at least one line", an FK from OrderLine to PurchaseOrder alone is insufficient. That is an invariant spanning **multiple records** and state transition timing, which usually must be enforced in business logic inside a transaction.

## 12. Cascade Is Not "Linking", and Removing a Link Is Not Always Deleting an Entity

When one entity references another, do not assume every operation on the first entity should propagate to the second.

### 12.1. Common JPA Cascades

| CascadeType | Effect when calling an operation on the source entity |
|---|---|
| `PERSIST` | Propagates persist to linked entities |
| `MERGE` | Propagates merge |
| `REMOVE` | Propagates remove |
| `REFRESH` | Propagates refresh |
| `DETACH` | Propagates detach |
| `ALL` | Combines all the above types |

**Cascade expresses persistence operation lifecycle ownership, not cardinality.**

Examples:

- `PurchaseOrder → OrderLine`: a line completely depends on the order, so `cascade = ALL` can be used.
- `OrderLine → Product`: products are shared catalog data, typically **do not cascade REMOVE**.
- `PurchaseOrder → Customer`: customers exist independently, typically **do not cascade REMOVE**.
- `Student ↔ Course`: both sides are independent, do not cascade REMOVE just because they are linked.

Without cascade PERSIST, referencing a transient target entity may cause the provider to throw an error on flush; the fix is to persist the target entity per domain rules or use an existing managed target, rather than turning on cascade ALL arbitrarily.

### 12.2. `orphanRemoval = true` Differs from `CascadeType.REMOVE`

Suppose `PurchaseOrder.lines` uses:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
~~~

- `CascadeType.REMOVE`: when removing the order, the remove operation can propagate to linked lines.
- `orphanRemoval = true`: when a line is detached from the order's containment relationship according to JPA rules, that line can be deleted at flush time.

In models with independent lifecycles like `Customer ↔ PurchaseOrder`, **do not blindly configure orphanRemoval** if you only want to transfer an order from one customer to another or preserve order history when a customer becomes inactive.

### 12.3. Database `ON DELETE CASCADE` Is a Different Mechanism

`ON DELETE CASCADE` is a database FK behavior; JPA cascade is coordinated by the ORM. Both mechanisms can coexist, yet they are not equivalent regarding entity callbacks, the persistence context, or the SQL the provider emits.

If data is deleted via native SQL or another system, DB-level constraints directly apply to that flow. When designing relationships, explicitly decide deletion behavior across domain, JPA, and database layers.

## 13. Fetching: Having a Link in Java Does Not Mean Loading Everything Always

JPA defaults have different fetching policies:

| Annotation | JPA default | Notes |
|---|---|---|
| `@ManyToOne` | `EAGER` | Usually consider `LAZY` and choose appropriate queries |
| `@OneToOne` | `EAGER` | LAZY to-one may have implementation limitations |
| `@OneToMany` | `LAZY` | Collection can be loaded on access |
| `@ManyToMany` | `LAZY` | Iterating the collection can issue additional SQL |

`FetchType.LAZY` is a request/hint per the specification to the provider in certain contexts, whereas `EAGER` expresses an upfront loading requirement under the contract. Inspect actual SQL to see how the provider handles fetching.

### 13.1. The N+1 Queries Problem

Example fetching 100 orders then reading the customer name:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getId());
}
~~~

If unloaded customer data is accessed, the ORM may execute many extra queries. In the snippet above, only the ID is read; the provider might resolve the proxy ID without fully loading, so to demonstrate N+1 clearly, accessing another attribute like `getFullName()` is a better scenario to observe.

When a screen needs both the order and customer name, you can explicitly use a fetch join:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "JOIN FETCH o.customer",
    PurchaseOrder.class
).getResultList();
~~~

Or use an EntityGraph/projection to select the data needed for the use case. Do not make every relationship EAGER just to avoid an N+1 query: loading too much of the graph can also degrade performance.

### 13.2. Pagination and Collection Fetch

Fetch-joining a `@OneToMany` collection in a paginated query can duplicate SQL rows, making page results unpredictable and, depending on the provider, forcing in-memory pagination.

Common approaches include:

1. Paginate the root entity list with a query fetching only IDs or summary data.
2. Load details/collections for the current page's set of IDs with an appropriate follow-up query.
3. Use DTO projections if the UI only needs aggregated fields.
4. Check SQL and performance against real data.

**Entity relationships model the domain; loading strategies should be designed per read need.**

### 13.3. LazyInitializationException

With Hibernate, accessing a LAZY collection outside an active persistence context/session can lead to `LazyInitializationException`. For example, returning an entity directly from a REST controller after the transaction ends and having the serializer try to read `order.lines`.

The usual solution is to prepare a DTO inside a service with an appropriate transaction or preload required parts; do not expect the serializer to traverse arbitrary associations without a plan.

## 14. Place Links in the Domain Without Letting Entities Cross System Boundaries

A decision more important than annotations is **whether two objects belong to the same persistence model**.

Examples:

- `PurchaseOrder` and `Customer` are in the same database and persistence unit, accessed via ORM → `@ManyToOne` may fit.
- `PurchaseOrder` needs to reference a customer in an independent CRM service with a separate DB → store `customerExternalId` or a reference identifier, fetching data via API/events. Do not force a JPA `@ManyToOne` across two databases/services as if they shared a persistence context.
- Product changes name/price over time → OrderLine can reference Product for the current product, **while storing a snapshot** of price/name at ordering time if business rules require immutable history.
- Different domain aggregates need to be updated independently → can reference by ID instead of holding deep object associations if that clarifies boundaries and limits data loading.

JPA associations shine for relationships handled within a unified ORM model, yet they do not replace distributed system consistency rules or domain aggregate choices.

### 14.1. Entity Reference or Storing Only the Foreign Key?

There are two ways to represent the same FK:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

or:

~~~java
@Column(name = "customer_id")
private Long customerId;
~~~

The first offers object navigation and leverages JPA mapping. The second stores the ID value directly, useful when avoiding dependencies on another domain's entity or when only a simple reference is needed.

If using **both fields mapped to the same column**, avoid having both mappings write to the FK. One option is making the ID field read-only with `insertable = false, updatable = false`, though you must understand state synchronization and why two representations are needed. Usually it is better to pick one clear source of truth per use case.

## 15. Example Transaction Creating an Order with Proper Links

Suppose the application has:

- Existing Customer and Product.
- A new PurchaseOrder.
- OrderLine as a dependent component of PurchaseOrder.
- PurchaseOrder with `@OneToMany(mappedBy = "order", cascade = ALL, orphanRemoval = true)` as shown earlier.

A Spring service can implement:

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;

@Service
public class OrderService {

    private final EntityManager entityManager;

    public OrderService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public Long createOrder(
        Long customerId,
        Long productId,
        int quantity
    ) {
        Customer customer =
            entityManager.find(Customer.class, customerId);

        Product product =
            entityManager.find(Product.class, productId);

        if (customer == null || product == null) {
            throw new IllegalArgumentException(
                "Customer or product does not exist"
            );
        }

        PurchaseOrder order = new PurchaseOrder(customer);

        // Example price determined by business policy.
        BigDecimal unitPrice = new BigDecimal("125000.00");
        order.addLine(product, quantity, unitPrice);

        entityManager.persist(order);

        // Cascade PERSIST saves OrderLine within the same unit of work.
        // The actual operation still requires transaction commit to succeed.
        return order.getId();
    }
}
~~~

This sample code illustrates associations, not a full pricing workflow; a real application must verify catalog/promotional prices, calculate taxes, check inventory, and guard against concurrency as required.

If IDENTITY is used, when the ID appears may be tied to when the provider executes INSERT; if SEQUENCE/UUID is used, the ID may be available earlier. `@Transactional` in Spring coordinates commit at the appropriate transaction boundary. If a method participates in an existing transaction, callers of sub-methods may still receive an ID before the outermost transaction commits.

### 15.1. Why Not Call `persist(customer)` and `persist(product)` Again?

Customer and Product are existing entities. They were fetched via `find` in the current persistence context and have DB-verified identities. Cascade from OrderLine to Product is not enabled, so JPA only saves the new order line and uses the FK pointing to Product.

Do not arbitrarily instantiate a `new Product()` and just populate its ID as if it were a valid managed entity. If you want to reference an existing target entity without loading all its attributes, `EntityManager.getReference(Product.class, productId)` can be considered when the domain contract and existence checks fit; the provider may defer DB access, so missing-entity errors might be detected later.

### 15.2. Where Should Constraints Be Checked?

- **Before persist:** validate input and domain rules (quantity > 0, order has lines, valid price).
- **Inside the transaction:** fetch entities to link, check state, and apply changes consistently.
- **In the database:** FK, NOT NULL, UNIQUE, CHECK protect integrity under concurrent access.
- **At commit:** handle exceptions and rollback; do not treat an assigned ID as proof of successful persistence.

Syntactically valid relationships updated outside a transaction or bypassing constraints can still produce business data errors.

## 16. Equality, Collections, and Serialization Cycles

### 16.1. `equals()`/`hashCode()` on Entities

A JPA entity's identity is tied to its primary key, yet an auto-generated key may not exist before persist. If a new entity is placed into a `HashSet` and its `hashCode()` changes once the ID is assigned, the collection can behave unexpectedly.

Do not blindly generate `equals()`/`hashCode()` based on **all fields and all relationships**, especially with bidirectional associations. That can trigger infinite loops or unintended LAZY loads. Choose an equality policy aligned with the domain and ID lifecycle; for examples using `Set`, establish that policy before production use.

### 16.2. JSON Can Be Cyclic

A bidirectional graph:

~~~text
Customer.orders -> PurchaseOrder.customer -> Customer.orders -> ...
~~~

If entities are returned directly from a REST API, the serializer can enter a loop or trigger many lazy loads. Instead of overusing annotations to hide all links, it is usually better to use DTOs specifying the exact data the API needs to return:

~~~java
public record OrderSummaryDto(
    Long orderId,
    Long customerId,
    int lineCount
) {}
~~~

The service can query/project and construct DTOs within an appropriate transaction boundary. Data sent to clients does not need to mirror the entire object graph in the persistence context.

### 16.3. `toString()` and Logging

Do not automatically include relationship collections or sensitive values in `toString()`. Logging an entity can trigger lazy loading, expose unintended data, or cause infinite recursion.

## 17. Common Mistakes When Translating Business Relationships to JPA

| Symptom | Common cause | Resolution |
|---|---|---|
| Added to `customer.orders` but FK does not change | Only edited inverse side, did not update `order.customer` | Update owning side and sync via helper |
| Invalid `mappedBy` | Used SQL column name instead of Java field | `mappedBy = "customer"` if field is `customer` |
| 1-1 relationship has multiple profiles for one account | Missing UNIQUE constraint on FK | Define UNIQUE FK in the DB |
| Removed OrderLine but it remains in DB | Only removed from inverse collection, or missing `orphanRemoval`/delete operation | Check lifecycle, owning side, and transaction |
| Deleting order also deletes Product | Cascade REMOVE placed on shared relationship | Only cascade along lifecycle ownership |
| JPA tries to create an unwanted join table | Unidirectional One-to-Many configured without specifying expected mapping | Check `mappedBy`/`@JoinColumn`/`@JoinTable` and DDL |
| Order has two lines with the same Product but mapping fails | Used bare Many-to-Many and lost per-line metadata | Model OrderLine as an associative entity |
| N+1 queries when iterating data | LAZY/EAGER access paths not designed for the use case | Use fetch join, EntityGraph, or suitable projection |
| LazyInitializationException in REST | Serializer accessed association after context closed | Build DTOs and load data inside the right transaction |
| SQL reports FK violation | Referenced entity does not exist, or not persisted in proper order/cascade | Ensure target is managed/exists and inside transaction |
| Duplicate enrollment in the same term | Missing UNIQUE constraint matching business rules | Design unique key including term |
| Bidirectional references cause recursion | Serializer/equality/toString traverses both sides | Use DTOs and explicit equality/logging policies |
| Deleting customer loses historical orders | Inappropriate cascade/DB deletion policy | Define history retention, soft delete, or restrict deletion |
| "At least 1 line" collection is still empty | ORM cardinality does not automatically enforce min-count | Validate invariant upon confirmation in a transaction |

When encountering errors, trace backward from the business requirement: **is the relationship understood properly, is the foreign key on the right side, and which operation should change the real data?** Only then inspect the SQL emitted by the provider.

## 18. Decision Workflow for Mapping a New Relationship

You can follow this workflow when receiving a new user story.

### Step 1: Write Clear Business Statements in Both Directions

Example:

> "An order has many lines; each line must belong to exactly one order."

Note separately:

- From order to lines: 0..n during creation.
- From line to order: exactly 1.
- When confirming the order: line count must be at least 1.
- A line has no meaning outside an order.

### Step 2: Choose Entity or Value Object

If the object has identity and is updated/deleted independently or referenced from multiple places, consider an entity. If it is merely a set of attributes of another entity with no independent identity needed, consider an embeddable.

### Step 3: Choose the Physical Relationship Structure

Place the FK on the child table for many-to-one; add UNIQUE for one-to-one; use a join table for pure many-to-many; create an intermediate entity when the link has attributes or its own lifecycle.

### Step 4: Choose Necessary Navigation Directions

Start with the direction sufficient for the use case. Add the reverse direction only if it benefits domain logic or querying. Data navigation can be achieved via repository queries without necessarily holding a collection in the entity.

### Step 5: Choose Owning Side and Specify Mapping

Use `@JoinColumn`/`@JoinTable` to show where the link is stored, and `mappedBy` on the inverse side if mapped bidirectionally. Verify column names, table names, and Java field names are not confused.

### Step 6: Decide Lifecycle

Does the link imply co-existence or merely a reference? Only enable cascade PERSIST/REMOVE or orphanRemoval when the domain relationship truly requires operation propagation. Shared entities should generally not be deleted alongside referencing entities.

### Step 7: Design Fetching for Use Cases

Choose LAZY where appropriate and proactively fetch data needed for pages/lists/reports. Inspect query plans with larger datasets; avoid N+1 and avoid indiscriminate collection fetching during pagination.

### Step 8: Protect Invariants and Transactions

Validate quantities, status conditions, edit permissions, and integrity in services/domain. Add corresponding DB constraints. Do not report business success before the transaction actually commits.

## 19. Applied Exercises

### Exercise 1: Customer and Order

Requirement: a customer can have many orders; each order must have a customer. The main screen only navigates from order to customer; there is no need to traverse `customer.orders`.

**Question:** Is it mandatory to create `@OneToMany` on Customer?

**Answer:** No. You can just use `@ManyToOne(optional = false)` on `PurchaseOrder.customer`, paired with FK `customer_id NOT NULL`. If a list of orders is needed, a repository query by customer ID is sufficient.

### Exercise 2: Enrollment with Grades

Requirement: students take many courses; a course has many students; each enrollment has a registration date and a grade.

**Question:** Should you use bare `@ManyToMany` or an `Enrollment` entity?

**Answer:** `Enrollment` is the more appropriate associative entity because the registration date and grade belong to the enrollment, not solely to Student or Course. That entity has two `@ManyToOne` mappings. A UNIQUE constraint should be designed according to the one-per-term rule.

### Exercise 3: Adding to the Inverse Collection

~~~java
customer.getOrders().add(order);
entityManager.flush();
~~~

`Customer.orders` is declared with `@OneToMany(mappedBy = "customer")`, but `order.customer` is still `null`.

**Question:** Why might the FK fail to be persisted properly?

**Answer:** `PurchaseOrder.customer` is the owning side. Modifying only the inverse collection does not synchronize the association. Assign the owning side and keep both sides consistent via a helper.

### Exercise 4: Cascade REMOVE on Product Relationship

~~~java
@ManyToOne(cascade = CascadeType.REMOVE)
private Product product;
~~~

An OrderLine is deleted while the Product is still referenced by other orders.

**Question:** What is the risk?

**Answer:** Cascade REMOVE may attempt to delete the shared Product, leading to an FK violation or loss of catalog data. Do not cascade-delete independent objects merely because an association is declared.

### Exercise 5: An Account Has at Most One Profile

The database has table `account_profile(account_id, bio)` where `account_id` is an FK without UNIQUE.

**Question:** Is just adding `@OneToOne` enough to enforce the rule?

**Answer:** No. Actual uniqueness must be established in the database (such as UNIQUE or using a shared primary key) and kept synchronized between mapping and schema.

### Exercise 6: Product Price History

Product currently costs 150,000 VND, but a user placed an order when the price was 120,000 VND.

**Question:** Does having OrderLine hold only `@ManyToOne Product` and read `product.currentPrice` satisfy the historical requirement?

**Answer:** No, if the invoice needs to preserve the price at ordering time. OrderLine must store a unit price snapshot when the line is created. The Product relationship references the current catalog item, not a replacement for historical data.

## 20. Core Takeaways

~~~text
Business statement
    |
    v
Identify entities and value objects
    |
    v
Determine cardinality + optionality
    |
    v
Choose FK / UNIQUE / join table / intermediate entity
    |
    v
Choose navigation direction and owning side
    |
    v
Configure @ManyToOne / @OneToMany / @OneToOne / @ManyToMany
    |
    v
Define cascade, orphanRemoval, fetch
    |
    v
Apply DB constraints + domain rules + transactions
~~~

Principles to remember:

1. **Translate business statements into a data model before choosing annotations.**
2. **Cardinality, optionality, and lifecycle** are three separate decisions; a many-to-one relationship does not automatically tell you whether cascading deletion applies.
3. **`@ManyToOne` usually lives on the entity holding the FK**; `mappedBy` goes on the inverse side and points to the **Java field name** of the owning side.
4. **Bidirectional relationships must be synchronized in memory on both sides**; changing only the inverse collection may not update the foreign key.
5. **Many-to-Many with its own data should usually be modeled as an intermediate entity**, such as `OrderLine` or `Enrollment`.
6. **Cascade and orphanRemoval must reflect lifecycle ownership**, avoiding deletion of shared entities like Customer, Product, and Course.
7. **JPA metadata does not replace DB constraints** and does not automatically enforce rules like "at least one line".
8. **Loading and transactions are separate decisions:** design fetching per use case, avoid N+1, and maintain consistency when updating multiple entities.
9. **Not every link between two concepts needs a JPA association**; sometimes an embeddable, an ID key, or an external service reference makes more sense.

When modeling this way, entity associations become an accurate expression of business rules and data structures, rather than just a set of annotations added for completeness.
