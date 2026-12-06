# Differences Between the Object Model and the Relational Data Model

When writing Java applications, we typically describe business logic using **objects**: a `PurchaseOrder` holds a reference to a `Customer` and contains a list of `OrderLine` items. However, a relational database stores information using **tables, rows, columns, primary keys, and foreign keys**. Both represent the same business domain, yet they carry very different assumptions about identity, relationships, access patterns, and data lifecycles.

This difference is commonly known as the **object–relational impedance mismatch**. Understanding it is foundational to using ORM and JPA properly: ORM helps map and synchronize the two representations, but it does not eliminate the differences in structure, querying, and transactions.

## 1. How Do the Two Models View the Same Business Domain?

Suppose a sales system needs to store orders. In Java code, we want to work in the language of the business domain:

```java
PurchaseOrder order = ...;
Customer customer = order.getCustomer();

for (OrderLine line : order.getLines()) {
    System.out.println(line.getProductSku() + ": " + line.getQuantity());
}
```

From the object perspective, an order is a node in an **object graph**. We navigate from one object to another via references or collections:

```text
PurchaseOrder #500
  ├── customer ────────> Customer #1 ("An")
  ├── status: CREATED
  └── lines
       ├── OrderLine #900 ("BOOK-01", quantity = 2)
       └── OrderLine #901 ("PEN-02",  quantity = 1)
```

A relational database stores the same information as follows:

**Table `customers`**

| id (PK) | full_name |
| --- | --- |
| 1 | An |

**Table `orders`**

| id (PK) | customer_id (FK) | status |
| --- | --- | --- |
| 500 | 1 | CREATED |

**Table `order_lines`**

| id (PK) | order_id (FK) | product_sku | quantity |
| --- | --- | --- | --- |
| 900 | 500 | BOOK-01 | 2 |
| 901 | 500 | PEN-02 | 1 |

No column in `orders` actually *contains a `Customer` object* or *contains a list of `OrderLine` objects*. The database stores **key values**, and the application must use queries to combine the corresponding rows.

For example, to fetch the order together with its customer and order lines in SQL:

```sql
SELECT o.id AS order_id,
       c.full_name,
       l.product_sku,
       l.quantity
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
JOIN order_lines AS l ON l.order_id = o.id
WHERE o.id = 500;
```

The query produces **two result rows**, because the order has two order lines. In Java, we usually want **one** `PurchaseOrder` object with a collection of two elements. Reconstructing the object structure from relational results is part of an ORM's job.

## 2. Comparing Core Concepts

| Perspective | Object Model (Java) | Relational Model (SQL) |
| --- | --- | --- |
| Unit of description | Class, interface, object | Table, row, column |
| Identity | Object reference; optional business ID | Primary key uniquely identifying a row |
| State | Fields and attributes in memory | Values stored in columns |
| Relationships | References and collections | Foreign keys, join tables, and `JOIN` operations |
| Behavior | Methods, encapsulation, polymorphism | Constraints, queries, triggers/procedures if any |
| Inheritance | `extends`, `implements`, virtual methods | No direct equivalent class inheritance in standard tables |
| Access | Navigating via `object.field` or getters | Set-based querying with `SELECT`, `JOIN`, `WHERE` |
| Lifetime | Objects can be created and garbage-collected in the process | Rows are persisted across multiple application runs |
| Mutation | Assigning fields, calling methods, mutating collections | `INSERT`, `UPDATE`, `DELETE` inside transactions |
| Integrity rules | Validation and business invariants in Java | `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, transactions |

This table is a comparison aid for learning, **not a rule that "one class always equals one table"**. One class can be mapped to multiple tables; multiple classes can share one table; and some classes such as DTOs or services do not need to be mapped to the database at all.

## 3. Object Identity Differs from Primary Keys

### 3.1. One Row Can Correspond to Multiple Java Objects at Different Times

In Java, `a == b` checks whether two variables point to the same object instance. `a.equals(b)` depends on how the class defines equality. In a database, two queries for the row with primary key `500` still refer to the same **logical record**, even if the data is read at different times.

```java
PurchaseOrder a = entityManager1.find(PurchaseOrder.class, 500L);
PurchaseOrder b = entityManager2.find(PurchaseOrder.class, 500L);

// Two different EntityManagers / persistence contexts:
// a and b can be two distinct Java objects,
// even though both represent the row orders.id = 500.
```

JPA provides a **persistence context** to track entities. Within the *same persistence context*, a given entity identity is represented by a single managed instance, avoiding conflicting managed copies of the same row. However, once an entity becomes `detached`, or is loaded in another context, you cannot rely on `==` to compare two records.

Writing `equals()`/`hashCode()` for a JPA entity requires considering the state before an ID is assigned, IDs generated upon saving, proxies, and collections like `Set`. You should not by default include all mutable fields in identity comparison. Conversely, **value objects** such as `Money` or `Address` are typically compared by their constituent values, because they have no independent identity like an entity.

### 3.2. Different Lifecycles

A Java object can exist before a SQL row exists; it can also continue to exist after the database session has closed. JPA distinguishes common states:

```text
new / transient --persist()--> managed --detach()/clear()/close()--> detached
                         │
                         ├── field changes --> tracked for writing at flush
                         └── remove() --> removed --> deleted when synced to DB
```

- **New/transient:** the object has been created but does not belong to a persistence context yet.
- **Managed:** JPA tracks the entity and its changes within the persistence context scope.
- **Detached:** the object remains in memory, but JPA no longer automatically tracks changes on that instance.
- **Removed:** the entity is marked for deletion and the delete operation will be synchronized to the database.

Therefore, `new PurchaseOrder(...)` is not yet equivalent to an `INSERT`, just as setting `order.status = PAID` does not necessarily immediately issue an `UPDATE`.

## 4. Object References Differ from Foreign Keys and JOINs

### 4.1. References Are Not Foreign Keys

In Java, `order.getCustomer()` returns a reference to `Customer`. In SQL, the column `orders.customer_id = 1` is just **a value**. A `FOREIGN KEY` constraint ensures that the value points to a valid row (per the DB's constraint policy), but it neither creates Java objects nor decides when to load data.

Key differences to remember:

- Objects express **navigation**: from an order to a customer.
- A database expresses **data relationships**: the set of rows in `orders` joins with the set of rows in `customers` on a key condition.
- In a database, you can query in both directions without declaring collections on both sides in Java classes.

In JPA, `@ManyToOne` and `@JoinColumn` typically describe the side holding the foreign key. If there is a bidirectional mapping, `mappedBy` indicates the inverse side; modifying the inverse collection **does not automatically guarantee** the foreign key is updated properly if the owning side is not synchronized.

### 4.2. A Collection Is Not a Table Column

`List<OrderLine>` lets an object hold multiple elements. In a normalized relational schema, each `OrderLine` is a row in `order_lines` with `order_id` pointing back to `orders`.

Some subtle but important differences:

- A Java collection can have an order; rows in a table **have no guaranteed default order**. To get a deterministic order, you need a position column, `ORDER BY`, or an appropriate order mapping such as `@OrderColumn`.
- `Set` in Java relies on `equals()` and `hashCode()` rules; uniqueness in the DB relies on `PRIMARY KEY`/`UNIQUE`.
- Many-to-many relationships typically require a **join table**, such as `student_courses(student_id, course_id)`. If the relationship carries attributes such as `enrolled_at` or `grade`, consider modeling the join record itself as an entity.

### 4.3. One Object Graph Does Not Mean One Query

`order.getCustomer().getFullName()` looks like a normal field access. Yet when `customer` is lazy-loaded, the JPA provider may have to execute an additional query. This explains why the exact same Java code can have vastly different I/O costs depending on the query and relationship fetch strategy.

## 5. Encapsulation and Inheritance Do Not Appear Directly in Tables

### 5.1. Behavior Belongs to Objects; Tables Primarily Store State

A class can protect business invariants with methods:

```java
public void changeQuantity(int newQuantity) {
    if (newQuantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }
    this.quantity = newQuantity;
}
```

The database also needs corresponding constraints to protect data against operations from multiple applications or scripts:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

These two layers of rules serve two purposes: objects express and enforce business behavior conveniently in Java; the database protects the integrity of shared data. **Validation in Java alone is not enough** if the system has other write paths.

### 5.2. Inheritance Has No Exact Counterpart in SQL

Java example:

```java
abstract class PaymentMethod { /* ... */ }
class CardPayment extends PaymentMethod { /* ... */ }
class BankTransfer extends PaymentMethod { /* ... */ }
```

Relational tables do not natively understand `extends` or polymorphic method calls. JPA can map an entity hierarchy using one of several common strategies:

| Strategy | Storage Layout | Common Trade-offs |
| --- | --- | --- |
| `SINGLE_TABLE` | Entire hierarchy in one table with a type discriminator column | Simpler queries; many columns do not apply to every subtype and may be `NULL` |
| `JOINED` | Parent table holds shared attributes; child tables hold subtype-specific attributes | Better normalization; loading subtype objects may require `JOIN`s |
| `TABLE_PER_CLASS` | Each concrete entity class has a table containing its required attributes | Polymorphic queries can be complex and costly due to unioning result sets |

This is a **storage design decision**, not a mechanical transformation from `extends` into a `FOREIGN KEY`. In many domains, composition or ordinary associations are more appropriate than entity inheritance.

## 6. Differences in Data Types, `null`, and Nested Structures

Java supports nested objects, enums, collections, immutable types, and domain types. SQL uses column types and database storage rules. When mapping, the representation must be explicitly defined:

| Java | Common SQL Type | What to Watch Out For |
| --- | --- | --- |
| `String` | `VARCHAR`, `TEXT` | Length limits, collation, data normalization |
| `BigDecimal` | `DECIMAL(p, s)` / `NUMERIC` | Choose precision and scale for currency; avoid `double` for exact monetary amounts |
| `LocalDate` | `DATE` | Represents date only, without time zone |
| `LocalDateTime` | `TIMESTAMP` | Does not carry time zone info; standardize interpretation |
| `Instant` | Timestamp type suited to DB/provider | UTC convention and how the driver/provider converts it |
| `enum` | String or numeric column | `EnumType.STRING` is usually more stable than ordinal when enum order changes |
| `Address` as value object | Columns in the owning table, or a separate table | Can use `@Embeddable`/`@Embedded` for embedded structures |
| `List<T>` | Child table / join table | Not stored as a list-typed field by default |

**`null` is not identical either.** In Java, `null` is a special reference value; `int` cannot hold `null`, while `Integer` can. In SQL, `NULL` represents an unknown or absent value per schema design, and comparisons use **three-valued logic**. For instance, `column = NULL` does not match empty rows; `column IS NULL` must be used.

In JPA, `optional = false` and `@Column(nullable = false)` describe mapping intent, but the system should have actual `NOT NULL`/`FOREIGN KEY` constraints in the schema. Database constraints are what guarantee consistency even when data is updated outside JPA.

## 7. JPA Mapping Example: From Classes to Tables

To see clearly what ORM does, let's map the order example from the beginning. Here is a simplified relational schema:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);

CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_lines_order ON order_lines(order_id);
```

The Java snippets below belong in **separate files**; `import` statements are omitted to focus on the mapping. Annotations such as `@Entity`, `@Id`, and `@ManyToOne` belong to `jakarta.persistence` (some legacy JPA projects use the `javax.persistence` package).

**`Customer.java`**

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    protected Customer() {} // JPA requires a no-arg constructor

    public String getFullName() {
        return fullName;
    }
}
```

**`OrderStatus.java`**

```java
public enum OrderStatus {
    CREATED, PAID, CANCELLED
}
```

**`PurchaseOrder.java`**

```java
@Entity
@Table(name = "orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @OneToMany(mappedBy = "order",
               cascade = CascadeType.ALL,
               orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Long id, Customer customer) {
        this.id = id;
        this.customer = customer;
        this.status = OrderStatus.CREATED;
    }

    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }

    public void addLine(OrderLine line) {
        lines.add(line);
        line.attachTo(this); // synchronize the foreign key owning side
    }
}
```

**`OrderLine.java`**

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_sku", nullable = false, length = 50)
    private String productSku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(Long id, String productSku, int quantity) {
        if (quantity <= 0) throw new IllegalArgumentException("quantity");
        this.id = id;
        this.productSku = productSku;
        this.quantity = quantity;
    }

    void attachTo(PurchaseOrder order) { this.order = order; }
    public String getProductSku() { return productSku; }
    public int getQuantity() { return quantity; }
}
```

From this example, the mapping rules can be read directly:

| Annotation | Meaning Across the Two Models |
| --- | --- |
| `@Entity` / `@Table` | The entity class represents persisted data mapped to tables `customers`, `orders`, `order_lines` |
| `@Id` | Attribute serving as entity identifier, mapped to the primary key in the example |
| `@Column` | Java field stored in an SQL column with metadata such as name, length, and nullability |
| `@ManyToOne` / `@JoinColumn` | Java reference `order.customer`/`line.order` linked to a foreign key |
| `@OneToMany(mappedBy = "order")` | Collection `order.lines` is the inverse side of the relationship owned by `OrderLine.order` |
| `cascade = ALL` | Certain JPA lifecycle operations on the order are propagated to its order lines |
| `orphanRemoval = true` | An order line removed from the owning relationship can be deleted when the persistence context synchronizes |
| `@Enumerated(EnumType.STRING)` | Java enum stored by string name such as `CREATED`, rather than enum numeric ordinal |

The example uses **manually assigned IDs** to make primary keys easy to follow. In real projects, you can choose `@GeneratedValue` with an appropriate sequence/identity matching the database setup. JPA `cascade` is an entity operation propagation rule; it is **not synonymous** with `ON DELETE CASCADE` on a SQL foreign key.

### A Write Operation from Java and SQL Perspectives

In an environment using `EntityManager` with *resource-local transactions*, an illustrative snippet might be:

```java
EntityManager em = ...;
em.getTransaction().begin();

Customer customer = em.find(Customer.class, 1L);
PurchaseOrder order = new PurchaseOrder(500L, customer);
order.addLine(new OrderLine(900L, "BOOK-01", 2));
order.addLine(new OrderLine(901L, "PEN-02", 1));

em.persist(order);
em.getTransaction().commit();
```

The application builds **an object graph** and asks JPA to persist `order`. The JPA provider translates entity states into corresponding SQL operations, typically including one `INSERT` for `orders` and two `INSERT`s for `order_lines` (statement ordering and execution timing are decided by the provider according to constraints). Thanks to `cascade`, the new `OrderLine` instances are persisted as well. `Customer #1` already exists; we do not need to re-insert the customer.

In Spring/Jakarta EE applications, transactions are usually managed by the framework/container, so transaction demarcation looks different. The snippet above only serves to show the translation between object operations and SQL row operations.

## 8. Loading Data: Object Navigation vs. Set-Based Querying

A single SQL statement can process thousands of records as a set. Conversely, Java code tends to iterate over individual objects and call getters sequentially. Without a deliberate data-loading design, this difference easily causes performance issues.

Consider:

```java
List<PurchaseOrder> orders = entityManager
    .createQuery("SELECT o FROM PurchaseOrder o", PurchaseOrder.class)
    .getResultList();

for (PurchaseOrder o : orders) {
    System.out.println(o.getCustomer().getFullName());
}
```

If `customer` is lazy-loaded, the result has 100 orders, and the associations are not yet loaded, the provider **may** issue one query to fetch the order list and then fire many additional queries to fetch customers. This situation is called the **N+1 query problem**. The actual query count depends on the number of distinct customers, caching, batching, fetch strategy, and the provider.

If the use case genuinely needs customer data for all orders, you can design the query proactively:

```java
List<PurchaseOrder> orders = entityManager
    .createQuery(
        "SELECT o FROM PurchaseOrder o JOIN FETCH o.customer",
        PurchaseOrder.class
    )
    .getResultList();
```

`JOIN FETCH` instructs JPA to load the `customer` association along with the order results. For a listing page that only needs order ID and customer name, a **DTO projection** selecting only the needed columns is sometimes better than loading entire entities. For one-to-many collections, a fetch join also requires considering SQL row multiplication, pagination, and deduplicating root entities.

The reverse direction is also worth noting: `FetchType.LAZY` does not guarantee that every access is safe after the transaction/persistence context ends. If the provider has not loaded an association, reading it once the context is closed can fail (Hibernate typically throws `LazyInitializationException`). You should determine the required data within the transaction boundary rather than assuming an entity graph is always fully loaded.

## 9. Object Mutations, Transactions, and Concurrent Data

In Java, changing a field is an in-memory operation; in a database, changes must go through a transaction and respect constraints, locks, and isolation levels.

### 9.1. Dirty Checking and `flush`

When an entity is in the managed state, the JPA provider typically tracks changes:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 500L);
// Call a business method to change state, e.g., order.markPaid().
// On flush/commit, the provider synchronizes applicable changes as SQL UPDATE.
```

**`flush`** is the process of synchronizing persistence context changes to the database; **`commit`** decides that the transaction is durably confirmed. `flush` does not automatically mean the transaction is committed and can no longer be rolled back. SQL execution timing may differ from when Java calls a setter or `persist()`.

### 9.2. Multiple Objects Can Modify the Same Row Concurrently

Two users can open `orders.id = 500` in two separate transactions. Each holds a Java object copy and updates it. Without a control mechanism, the later write can overwrite the earlier change.

A common approach is **optimistic locking** using `@Version`:

```java
@Version
@Column(nullable = false)
private long version;
```

When using this field, the schema needs a corresponding `version` column. The provider checks the version on update; if the record has already changed, the transaction can receive an optimistic lock failure so the application can handle the conflict. This illustrates that object synchronization cannot be separated from database transaction and concurrency rules.

### 9.3. Database Constraints Remain the Last Line of Defense

For example, checking `quantity > 0` in a constructor prevents creating an invalid `OrderLine` through that code path, but does not prevent an SQL script from writing `quantity = -5`. `CHECK (quantity > 0)` in the database protects data across all write paths executed under that constraint. Similarly, use `FOREIGN KEY`, `UNIQUE`, and transactions for rules that must remain consistent at the storage layer.

## 10. Do Not Mechanically Map Every Java Concept to a Table

When designing a model, distinguish the role of each kind of object:

| Object Kind | Role | Approach with JPA |
| --- | --- | --- |
| **Entity** (`Customer`, `PurchaseOrder`) | Has identity, persists and changes over time | Typically uses `@Entity`, `@Id`, relationship mappings |
| **Value object** (`Address`, `Money`) | Expresses a value, typically immutable, compared by content | Can use `@Embeddable`, `@Embedded`, `AttributeConverter`, or another suitable mapping |
| **DTO** (`OrderSummary`) | Carries data for an API/UI, may aggregate multiple sources | Typically created via projection/mapping; not necessarily an entity |
| **Service** (`CheckoutService`) | Orchestrates use cases and business rules | Not a data row and does not need to be mapped to a table |

For example, `Address` consisting of `street`, `city`, and `postalCode` can be a value object embedded as columns in `customers`:

```java
@Embeddable
public class Address {
    private String street;
    private String city;
    private String postalCode;

    protected Address() {}
}

// Inside Customer:
@Embedded
private Address shippingAddress;
```

This is a case where **two Java classes are stored in a single row**, showing that the class ↔ table rule is not always 1–1. Conversely, `PurchaseOrder` and `OrderLine` should be separated because order lines have variable cardinality and a clear one-to-many relationship.

It is also important to distinguish **business entities** from **query-oriented data structures**. A domain object may be optimized for behavior such as `order.addLine(...)`, while a revenue report may need SQL `GROUP BY` or a DTO projection. You do not have to force all data-reading use cases through a single entity graph.

## 11. Common Mindset Mistakes When Learning ORM

**"One class must have exactly one table."** False in many cases: `@Embedded` can combine multiple classes into one row; inheritance has multiple strategies; DTOs need no tables; one entity can span multiple tables.

**"Calling a getter only reads memory."** Not always true for entities with lazy-loaded associations. A getter can trigger a query or fail when the context is no longer available.

**"Adding an element to a collection always keeps the foreign key right."** With bidirectional mappings, you must keep both the collection side and the foreign key owning side consistent. In the example, `addLine()` both adds to `lines` and sets `line.order`.

**"`persist()` means the data is committed."** `persist()` places the entity under lifecycle management. SQL may be issued at another time; the transaction can still roll back.

**"Java validation can replace SQL constraints."** It should not. Business validation provides clear messages and behavior; SQL constraints protect data against every writer.

**"Loading more relationships with EAGER makes things easier."** Unplanned eager loading can make queries heavy, load unnecessary data, or trigger extra queries. Fetch plans should be designed per use case.

**"Entities behave like standalone objects after leaving a transaction."** A detached entity is no longer automatically dirty-checked; unloaded associations may be inaccessible. You must understand persistence context boundaries and how to update entities safely.

## 12. How to Think When Moving from Object-Oriented Design to a Relational Schema

Walk through the following questions in order:

1. **Which objects have their own identity?** Identify entities and primary keys. Structures that merely describe values can be value objects.
2. **What is the cardinality of each relationship?** One-to-one, one-to-many, many-to-many; from there determine foreign keys or join tables.
3. **Which data requires integrity at the DB level?** Add `NOT NULL`, `UNIQUE`, `CHECK`, foreign keys, and appropriate transaction rules.
4. **What shape does the use case need when reading data?** Choose entity navigation, fetch join, entity graph, projection, or aggregate queries according to the need.
5. **What is the create, update, and delete lifecycle of each entity?** Consider transactions, cascade, orphan removal, versioning, and data ownership boundaries.
6. **How might the model evolve?** Class changes can entail data and schema migrations; schema changes can affect queries, indexes, constraints, and mappings.

### Brief Reasoning Exercise

A course management application has `Student`, `Course`, and `Enrollment`. Each student can enroll in many courses; each course has many students. An enrollment also has `enrolledAt` and `finalGrade`.

- **In Java:** `Student` can hold a collection of `Enrollment`; each `Enrollment` references a `Course` and carries the grade/enrollment date information.
- **In SQL:** create `students`, `courses`, `enrollments`; the `enrollments` table has foreign keys `student_id`, `course_id` and two business columns `enrolled_at`, `final_grade`. You can add `UNIQUE(student_id, course_id)` if each student may enroll only once per course.
- **In JPA:** mapping `Enrollment` as a separate entity is usually easier to extend than a plain `@ManyToMany`, because the relationship itself has state and a lifecycle to manage.

This scenario illustrates the core point: **a relationship in an object graph is not merely a technical link**; when a relationship carries business data, the relational model and the object model must be designed together to reflect its meaning accurately.

## Conclusion

The **object model** focuses on objects with identity, state, behavior, encapsulation, and in-memory references. The **relational model** focuses on sets of rows, keys, constraints, queries, and durable transactions. JPA/ORM bridges these two worlds via mappings, persistence contexts, state management, and SQL generation; developers still need to understand how data is actually stored, queried, and updated.

When looking at a line of code like `order.getLines()`, ask yourself at the same time: **which table stores this collection, which key joins it, which query loads it, which transaction mutates it, and which constraints protect it?** Being able to answer those questions is the foundation for building Java applications with ORM/JPA that are business-accurate, consistent, and performant.
